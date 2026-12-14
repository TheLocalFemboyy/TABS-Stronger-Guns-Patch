import argparse, hashlib, json, re, shutil, os
from pathlib import Path
HERE = Path(__file__).resolve().parent
DEFAULT = None
MARK = '-- TABS_DAMAGE_REBALANCE_BRIDGE_V1'
IDS = ('3851845883','3148138736','3148143301','3735646417')


def discover():
    candidates = []
    if os.name == 'nt':
        import winreg
        for hive, key in [(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"), (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam"), (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam")]:
            try:
                with winreg.OpenKey(hive, key) as handle:
                    for field in ('SteamPath','InstallPath'):
                        try: candidates.append(Path(winreg.QueryValueEx(handle,field)[0]))
                        except OSError: pass
            except OSError: pass
    for env in ('ProgramFiles(x86)','ProgramFiles'):
        if os.environ.get(env): candidates.append(Path(os.environ[env])/'Steam')
    # The mod itself may be installed inside the correct Workshop library.
    for parent in HERE.parents:
        if parent.name == '1167630': candidates.append(parent)
    libraries = list(candidates)
    for steam in candidates:
        vdf = steam/'steamapps'/'libraryfolders.vdf'
        if vdf.is_file():
            for path in re.findall(r'"path"\s*"([^"\n]+)"',vdf.read_text(encoding='utf-8-sig',errors='replace')):
                libraries.append(Path(path.replace('\\\\','\\')))
    roots = []
    for library in libraries:
        root = library if library.name == '1167630' else library/'steamapps'/'workshop'/'content'/'1167630'
        if root.is_dir() and root not in roots: roots.append(root)
    return sorted(roots,key=lambda r:sum((r/i).is_dir() for i in IDS),reverse=True)

def lua_table(d):
    return '{\n' + ''.join('    ['+json.dumps(k, ensure_ascii=False)+'] = '+str(float(v))+',\n' for k,v in sorted(d.items()))+'}'

def engine(s, profiles):
    helper = MARK + '\nlocal tdrTools = '+lua_table(profiles['tools'])+'\nlocal tdrVehicles = '+lua_table(profiles['vehicles'])+r'''
local function tdrRadius(shell, weapon)
    local radius = tdrTools[weapon] or tdrVehicles[weapon]
    if not radius then
        local c = tonumber(shell.shellcaliber) or 7
        radius = math.min(7, math.max(0.15, 0.15 + c * (c >= 40 and 0.04 or 0.011)))
    end
    local kind = shell.type
    if kind == "smoke" or kind == "wp" or kind == "flare" or kind == "spall" or kind == "shrapnel" then return 0 end
    if kind == "he" or kind == "aphe" or kind == "hesh" then radius = radius * 1.3 end
    if kind == "heat" then radius = radius * 1.1 end
    return math.min(9, radius)
end
local function tdrHole(pos, radius)
    MakeHole(pos, radius, radius * 0.85, radius * 0.50, true)
end
local function tdrCrater(pos, dir, radius)
    -- Bounded, overlapping lobes, with a different outline at each impact.
    local axis = math.abs(dir[2]) < 0.9 and Vec(0,1,0) or Vec(1,0,0)
    local right = VecNormalize(VecCross(dir, axis))
    local up = VecNormalize(VecCross(right, dir))
    local phase = (pos[1]*13.17 + pos[2]*7.31 + pos[3]*19.73) % 6.283185
    tdrHole(pos, radius * 0.72)
    for i=1,7 do
        local angle = phase + i*6.283185/7 + 0.32*math.sin(phase+i*2.7)
        local reach = radius*(0.43 + 0.16*math.sin(phase+i*4.3))
        local offset = VecAdd(VecScale(right,math.cos(angle)*reach), VecScale(up,math.sin(angle)*reach))
        local size = radius*(0.35 + 0.12*math.cos(phase+i*3.1))
        tdrHole(VecAdd(pos,offset),size)
    end
end
local function tdrImpact(projectile, info, original)
    local pos = info.hitPos or info.newpos
    if pos then pos = VecCopy(pos) end
    local dir = info.dir or projectile.predictedVelocity
    if dir and VecLength(dir) > 0.0001 then dir = VecNormalize(dir) else dir = nil end
    local radius = projectile.tdrRadius or 0
    original(projectile, info)
    if not GetBool("level.tabs_damage_rebalance.enabled") then return end
    if projectile.tdrDone or not pos or radius <= 0 then return end
    projectile.tdrDone = true
    local kind = projectile.type
    local explosive = kind == "he" or kind == "heat" or kind == "aphe" or kind == "hesh" or radius >= 2
    if explosive and dir and radius >= 0.75 then
        tdrCrater(pos, dir, radius)
    else
        tdrHole(pos, radius)
    end
    if not dir then return end
    -- Additional game voxel impacts, not changes to the original ballistics.
    local layers = radius >= 0.35 and 3 or (radius >= 0.20 and 2 or 1)
    if explosive then layers = 1 end
    local cursor = math.max(0.10, radius * 0.55)
    local limit = layers == 3 and 6 or 3
    for layer=2,layers do
        local remaining = limit - cursor
        if remaining <= 0 then break end
        local origin = VecAdd(pos, VecScale(dir,cursor))
        local hit, dist = QueryRaycast(origin,dir,remaining)
        if not hit then break end
        local point = VecAdd(origin,VecScale(dir,dist))
        local size = radius * (layer == 2 and 0.75 or 0.5)
        tdrHole(point,size)
        cursor = cursor + dist + math.max(0.12,size*0.65)
    end
end
'''
    anchor = re.search(r'^function Shoot\(',s,re.M)
    if not anchor: raise ValueError('Shoot function missing')
    s=s[:anchor.start()]+helper+'\n'+s[anchor.start():]
    s,n=re.subn(r'(nextShell\.shellcaliber = shellInfo\.shellcaliber\[selected_shell\])',r'\1\n        SetBool("level.tabs_damage_rebalance.bridge_v3", true)\n        nextShell.tdrDone = false\n        nextShell.tdrRadius = tdrRadius(nextShell, shellInfo.tdrWeaponName or toolID or "")',s)
    if n!=1: raise ValueError(f'Unexpected projectile initialization count {n}')
    s,n=re.subn(r'(?m)^(\s*)(projectile\.projStats|projStats)\.SimulateImpact\(projectile,\s*info\)',r'\1tdrImpact(projectile, info, \2.SimulateImpact)',s)
    if n!=2: raise ValueError(f'Unexpected impact count {n}')
    return s

def framework(s):
    s,n=re.subn(r'(?m)^([ \t]*)(Shoot\(p, dir, shellInfo, rejectedbodies, vInfo\.controls\.aimDownSight,)',r'\1shellInfo.tdrWeaponName = Weapon.name or Weapon.id or ""\n\1\2',s)
    if n!=2: raise ValueError(f'Unexpected framework firing count {n}')
    return MARK+'\n'+s

def main():
    p=argparse.ArgumentParser(description='Reversible TABS bridge installer; close Teardown first.')
    p.add_argument('--root',default=DEFAULT); p.add_argument('--restore',action='store_true'); p.add_argument('--check',action='store_true'); p.add_argument('--detect',action='store_true'); args=p.parse_args()
    if args.detect:
        for candidate in discover():
            if all((candidate/i).is_dir() for i in IDS):
                print(candidate)
                return
        raise SystemExit(1)
    roots = discover() if not args.root else []
    if not args.root and not roots: p.error("Steam library not found; use --root")
    root=Path(args.root) if args.root else roots[0]
    hashes=json.loads((HERE/'source_hashes.json').read_text()); profiles=json.loads((HERE/'profiles.json').read_text(encoding='utf8'))
    for group in profiles.values():
        for k,v in group.items():
            if not isinstance(v,(float,int)) or not 0<=v<=9: raise ValueError(f'Invalid radius: {k}')
    if not all((root/i).is_dir() for i in IDS): raise SystemExit('Missing one or more required Workshop mods. Use --root to specify the Workshop folder.')
    pending=[]
    for rel,expected in hashes.items():
        f=root/rel; backup=f.with_name(f.name+'.tdr-original')
        data=f.read_bytes(); original=backup.read_bytes() if backup.exists() else data
        if hashlib.sha256(original).hexdigest()!=expected: raise SystemExit(f'Unsupported source version: {rel}. No files changed.')
        if data!=original and MARK.encode() not in data: raise SystemExit(f'File already modified by another patch: {rel}. No files changed.')
        if args.restore:
            if backup.exists(): pending.append((f,backup,original,True))
        else:
            s=original.decode('utf-8-sig'); patched=framework(s) if f.name=='main.lua' else engine(s,profiles)
            pending.append((f,backup,patched.encode('utf8'),False))
    if args.check: print(f'Validated {len(hashes)} source files; no changes made.'); return
    for f,backup,data,restore in pending:
        if not restore and not backup.exists(): shutil.copy2(f,backup)
        tmp=f.with_name(f.name+'.tdr-tmp'); tmp.write_bytes(data); tmp.replace(f)
        if restore: backup.unlink()
        print(('Restored ' if restore else 'Patched ')+str(f.relative_to(root)))
    if not args.restore:
        print('Done. Enable [TABS] Stronger Guns Patch in Teardown to activate the bridge.')
if __name__=='__main__': main()

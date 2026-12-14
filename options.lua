function draw()
    UiPush()
    UiAlign("center middle")
    UiTranslate(UiCenter(), UiMiddle())
    UiColor(0.06, 0.08, 0.11, 0.98)
    UiRect(860, 500)
    UiTranslate(0, -205)
    UiColor(0.3, 0.95, 0.75)
    UiFont("bold.ttf", 32)
    UiText("[TABS] Stronger Guns Patch")
    UiTranslate(0, 48)
    UiColor(1, 0.76, 0.25)
    UiFont("bold.ttf", 23)
    UiText("Manual patching required!")
    UiFont("regular.ttf", 21)
    UiColor(1, 1, 1)
    local lines = {
        "1. Install Python 3 from python.org (Add Python to PATH).",
        "2. Locate this mod's folder and close Teardown.",
        [[Steam\steamapps\workshop\content\1167630\3855904927]],
        "3. Open the folder, type cmd in the address bar and press Enter.",
        "4. Run: python patch.py",
        "5. Detect Steam, check compatibility and install the patch.",
        "6. Restart Teardown and enable the mod.",
        " ",
        "Why do this? Teardown mods cannot edit other mod's Lua files.",
        "That is why an external patch installer is required.",
        " ",
        "Made by TheLocalFemboy"
    }
    for i=1,#lines do
        UiTranslate(0, 32)
        UiText(lines[i])
    end
    UiPop()
end

local enabledKey = "level.tabs_damage_rebalance.enabled"

function init()
    SetBool(enabledKey, true)
end

function tick(dt)
    SetBool(enabledKey, true)
end

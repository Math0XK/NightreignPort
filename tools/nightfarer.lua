-- Nightreign Port: Nightreign's skills, ultimate arts and passives in Elden Ring's player script.
-- Assembled by skills.py after the original script: NR_DEFINE and NR_SCRIPT hold Nightreign's scripts.
local ER = _G
local N = {}                    -- environment of Nightreign's functions
NF = {N = N, hero = 0, gauge = 0, time = 0, hits = {}, elements = {}, power = 0, parries = 0}
local NF = NF
local function env0(...) return env(...) end
local act0 = act

---- 1. Nightreign's script, in its own environment -------------------------------------------------------
N._G = N
N.setmetatable = function(t) return t end
setmetatable(N, {__index = ER})
for _, code in ipairs({NR_DEFINE, NR_SCRIPT}) do
  local f = loadstring(code, "nightreign"); setfenv(f, N); f()
end
NR_DEFINE, NR_SCRIPT = nil, nil
-- sprinting (fourth gait) only exists in these versions of shared functions: kept for part 3
local pace = {}
for _, k in ipairs({"SpeedUpdate", "ExecStop", "ExecDashTurn", "MoveStartonCancelTiming"}) do pace[k] = N[k] end
-- so does the roll of a landing from high up, which Nightreign's script asks for with a constant it never defines: it gets a number here
local tumble = N.ExecEvasion; N.ESTEP_LAND = 99
local stance = N.Master_Layer_onGenerate                 -- places the feet of each hero's standing posture
-- what both games define comes from Elden Ring; only what exists in Nightreign alone is kept
N._G, N.setmetatable, N.global = nil, nil, nil
local extra, common = {}, {}
for k, v in pairs(N) do         -- (removing a key while looping may make it run forever)
  if rawget(ER, k) ~= nil then common[#common + 1] = k
  elseif type(v) == "function" and (string.find(k, "_onUpdate$") or string.find(k, "_onActivate$") or string.find(k, "_onDeactivate$")) then extra[k] = v end
end
for _, k in ipairs(common) do N[k] = nil end
-- the game animates the weapon of the attacking hand: the skill objects are on the right one (claw shot: left in Nightreign)
function N.SetAttackHand() SetAttackHand(HAND_RIGHT) end
for k, v in pairs(extra) do ER[k] = v end          -- the engine looks these functions up by name
-- reading a variable Elden Ring's graph does not have silently aborts the function: it is then worth 0
local read, absent = GetVariable, {}
-- how far the stick is, from 0 to 1, or 2 to run fast. The game multiplies it by the size of the body, one frame in two: above 1.1, the Guardian (1.15) and the
-- Raider (1.12) kept starting to run fast, which costs stamina in a fight and turns their back to the locked enemy, even behind the shield
function NF.tilt(v) if type(v) == "number" and v > 1 and v < 1.6 then return 1 end; return v end
function NF.steady() local v = read("MoveSpeedLevel"); if NF.hero > 0 and NF.tilt(v) ~= v then SetVariable("MoveSpeedLevel", 1) end end
function N.GetVariable(k)
  if absent[k] then return 0 end
  local ok, v = pcall(read, k); if ok then return k == "MoveSpeedLevel" and NF.tilt(v) or v end
  absent[k] = true; return 0
end
for _, k in ipairs({"ExecGroundNonCombatAreaEnter", "ExecGroundNonCombatAreaLeave"}) do N[k] = function() return FALSE end end   -- Nightreign's areas

---- 2. what Nightreign's engine can tell and Elden Ring's cannot -------------------------------------------
local SKILL, ULTRA = 1001, 1002
local BASE = 9700000            -- status effects of the mod: +n character, +100+n recharge, +200 ultimate ready
local COOLDOWN = {8, 13.5, 10, 12, 12, 0, 0, 0, 12, 14}
N.ACTION_ARM_SKILL, N.ACTION_ARM_ULTRA = SKILL, ULTRA
local button = {[SKILL] = ACTION_ARM_L2, [ULTRA] = ACTION_ARM_R2}
local latch = {}
local function has(id) return env0(1116, id) == TRUE end
local function bool(x) return x and TRUE or FALSE end
local function give(id) act0(2002, id) end
local function keep(id)        -- brief effect, given again as soon as it ends: giving it earlier does not extend it
  if not has(id) then give(id) end
end
local function soft()          -- no fall damage: likewise, two effects taking turns
  if NF.time > (NF.soft_at or 0) + 0.5 then NF.soft_at = NF.time; NF.soft = NF.soft == 340 and 341 or 340; give(BASE + NF.soft) end
end
local function undying()       -- two 1.5 s effects given in turn: a single one would leave a frame without protection at each renewal
  if NF.time < (NF.relay or 0) then return end
  NF.relay = NF.time + 0.8; NF.turn = not NF.turn; give(BASE + (NF.turn and 330 or 333))
end
NF.has = has
local direct                    -- press read by the DLL (Y + trigger, or the keyboard key): Elden Ring's quick access swallows that one
local function held(a)          -- how long it is held; the action key no longer has to be held once the skill has started
  local d = direct(9540, a); local t = math.max(d, env0(1108, button[a]))
  if t <= 0 then latch[a] = nil; return 0 end
  return (latch[a] or 0 < d or 0 < env0(1108, ACTION_ARM_ACTION)) and t or 0
end
-- During an attack, the press waits for the next move to be allowed (122), as in Nightreign. The game remembers a press on the trigger, but not that the
-- action key went with it: once both are released, only the DLL knows (2). Without this, the trigger alone would strike or use the weapon art
local function other()           -- the player has asked for something else since
  for _, k in ipairs({ACTION_ARM_R1, ACTION_ARM_L1, ACTION_ARM_ROLLING, ACTION_ARM_USE_ITEM}) do if env0(1106, k) == TRUE then return true end end
end
local function asked(a)
  if direct(9541, a) > 0 or env0(122) == TRUE and direct(9541, a, 4) > 0 and not other() then return true end
  return env0(1106, button[a]) == TRUE and (0 < env0(1108, ACTION_ARM_ACTION) or direct(9541, a, 2) > 0)
end
-- Scholar's Analyse, Nightreign's keys: L2 weakens the enemies, R2 supports their own side, the skill again closes the view without doing anything.
-- L2 may be what just opened it: the triggers only count once released
local watching = N.PhotoShootCommonFunction
local function gazing() return NF.time - (NF.gazed or -1) < 0.1 end
NF.gazing = gazing
function N.act(id, ...) if id == 2018 and gazing() then return end; return act0(id, ...) end
function N.PhotoShootCommonFunction(...)
  NF.gazed = NF.time; if not has(100020) then give(100020) end
  if GetVariable("IsLockon") ~= true then env0(9552, math.ceil((NF.dt or 0.016) * 540)) end        -- the hero looks where the camera does
  if NF.view then                                      -- read here: what follows erases the request
    if N.ExecPhotoShoot() == TRUE then ResetRequest(); return TRUE end
    if asked(SKILL) then ResetRequest(); ExecEventHalfBlend(N.Event_PhotoShootFinish, (GetHalfBlendInfo())); return TRUE end
    return watching(...)
  end
  NF.view = env0(1108, ACTION_ARM_L2) <= 0 and env0(1108, ACTION_ARM_R2) <= 0 and held(SKILL) <= 0 and not asked(SKILL)
  SetAIActionState(); SetThrowAtkInvalid(); ResetRequest(); return ExecPassiveAction(FALSE, FALL_TYPE_DEFAULT, FALSE, FALSE)
end
function N.ExecPhotoShoot()
  if 0 < env0(1108, ACTION_ARM_ACTION) then return FALSE end          -- with the action key, the triggers are the skill and the ultimate art
  local function pressed(k) return env0(1106, k) == TRUE or 0 < env0(1108, k) end
  local mode = pressed(ACTION_ARM_L2) and 0 or pressed(ACTION_ARM_R2) and 1
  if not mode then return FALSE end
  SetVariable("IsBuffMode", mode); ExecEventHalfBlend(N.Event_PhotoShootAct, (GetHalfBlendInfo())); return TRUE
end
function NF.skill_ready()
  if NF.spare then return NF.hero > 0 and (NF.full_at or 0) - NF.time <= COOLDOWN[NF.hero] end      -- relic: two uses in store
  return NF.hero > 0 and not has(BASE + 100 + NF.hero)
end
function NF.ult_ready() return NF.hero > 0 and NF.gauge >= 100 and not NF.due end

-- options of nightfarer.ini, read by the DLL (native/src/lib.rs); without it, what depends on it is off
local FALL, CLIMB, RESCUE, SPIRITS, ARROWS, GAUGE, SPRINT = 0, 1, 2, 3, 4, 5, 6
local SAFE, SLOTS, RELICS, ARMOR, REST, SPELLS = 8, 9, 10, 11, 12, 13
local dll = env0(9500) == 1
function direct(id, a, used) return dll and env0(id, a == SKILL and 0 or 1, used or 0) or 0 end
-- the requests are erased (1): the press has been used. An action is under way (3), at each frame of an attack: it waits for its end
for k, way in pairs({ResetRequest = 1, SetAIActionState = 3}) do
  local ours = ER[k]; ER[k] = function(...) direct(9541, SKILL, way); direct(9541, ULTRA, way); return ours(...) end
end
local options = {[FALL] = 0, [CLIMB] = 0, [RESCUE] = 1, [SPIRITS] = 0, [ARROWS] = 1, [GAUGE] = 1, [SPRINT] = 1, [SAFE] = 0, [SLOTS] = 0, [RELICS] = 0, [ARMOR] = 0, [REST] = 0, [SPELLS] = 0}
local function choose() if env0(9500) == 1 then dll = true; for k in pairs(options) do options[k] = env0(9501, k) end end end
local function on(k) return options[k] ~= 0 end
NF.options, NF.on = options, on

local Q = {}
NF.query = Q
Q[369] = function() return bool(NF.skill_ready()) end
Q[370] = function() return bool(NF.ult_ready()) end
Q[371] = function() return NF.hero end
Q[411] = function() return bool(NF.landed) end       -- claw shot: the hero has reached the enemy or the place it grips, their momentum stops there
-- relics, and "it is night": the fight against a boss. Only then do running fast, sprinting and the jumps made from them use stamina, and running out
-- of it stops the sprint. The rest of the time it even comes back, at a quarter of its usual speed (see part 5)
Q[305] = function(k) return k == 627 and bool(NF.night) or FALSE end
-- downed hero: hits to receive, time left. Only the player's computer keeps this count; on the others, their body follows their moves
Q[372], Q[373] = function() return NF.mine and (NF.need or 0) or 1 end, function() return NF.mine and (NF.left or 0) or 45 end
Q[1011] = function() return 1 end
Q[2012] = function() local a = dll and env0(9522) or 999; if a == 999 then return FALSE end; NF.wall = a; return TRUE end      -- contact with a wall
Q[710], Q[711] = function() return dll and env0(9520) or 0 end, function() return dll and env0(9521) or 1 end      -- ledge within reach; arrival at the top
Q[412] = function() return NF.hook or 0 end        -- claw shot: 0 nothing, 1 scenery (the hero pulls themselves to it), 20 enemy too heavy (likewise), 21 enemy (it is pulled)
Q[413] = function() return 300 end
Q[375] = function() return NF.wings or 0 end       -- wings spread as long as the key is held, and the gauge lasts
Q[383] = function() return #NF.elements end
Q[389] = function() return 1 end
Q[423], Q[424] = function() return 0 end, function() return 1000 end
-- the Undertaker's charge has reached the enemy it is meant for: it stops there, and she leaps backwards
Q[425] = function() return bool(dll and NF.mine and env0(9561, env0(9531, 6), env0(9531, 5) >= 695000 and 1 or 0) == 1) end
Q[380], Q[381], Q[376] = function(k) return bool(on(SPIRITS) and NF.spirit == k or not on(SPIRITS) and NF.called) end, function() return TRUE end,
  function(k) return NF.fell[k] and 1 or 0 end                    -- a spirit that fell in battle only comes back with half its health
NF.fell = {}
Q[1122] = function(a) return button[a] and held(a) or env0(1108, a) end
local engine_variable = hkbGetVariable
function N.hkbGetVariable(k) if k == "ContactWallAngle" then return NF.wall or 0 end; return engine_variable(k) end
-- effects whose number Elden Ring already uses for something else (moveset.SHARED)
local SHARED = {[102000] = BASE + 540, [102010] = BASE + 541, [102022] = BASE + 542, [102150] = BASE + 543, [102300] = BASE + 544}
function N.env(id, ...)
  local q, a = Q[id], ...
  if q then return q(...) end
  if button[a] then
    if id == 1108 then return held(a) elseif id == 1106 then return bool(asked(a)) end
    return FALSE
  end
  if id == 1106 and a == 6 and NF.kick then return TRUE end
  if id == 1116 and SHARED[a] then return env0(id, SHARED[a]) end
  if id == 1116 and (a == 4100 or a == 4101) then return FALSE end          -- swamps and water: Nightreign lets you sprint there
  return env0(id, ...)
end
rawset(N, "SetSlowFeet", function()
  for _, k in ipairs({503520, 5520, 425, 426, 42312, 46328, 46329}) do if has(k) then return TRUE end end
  return FALSE
end)

---- 3. casting: action + left / right strong attack, as in Nightreign ------------------------------
-- After a blow, even a guarded one, Elden Ring keeps the right wrist in the resting grip until the next ordinary attack: the blade of a one-handed
-- weapon then points backwards in the hero's own moves. Nightreign lets go of it (ResetRightArmAdd)
local function loosen() SetVariable("RightArmAddWeight_a02", 0); SetVariable("RightArmAddWeight_a03", 0) end
local all = function(e) loosen(); SetAttackHand(HAND_RIGHT); ExecEventAllBody(e) end
local half = function(e, b) loosen(); SetAttackHand(HAND_RIGHT); ExecEventHalfBlend(N[e], b) end
local start = {
  [SKILL] = {
    function() NF.hook = 0; NF.landed = nil; SetVariable("AddFookShotBlend", 1); ResetRequest() end,
    function() all("W_WindAttackStart") end,
    function() SetVariable("HurtDaggerIndex", 0); SetVariable("HurtDaggerIndex00", 0); all("W_HurtDaggerAttack") end,
    false,
    function() NF.power = 0; all("W_SmashAttackStanceStart") end,
    function(b) half("Event_NecromanceModeStart", b) end,
    function(b)
      if #NF.elements == 3 then return NF.cocktail() end
      NF.absorb = true
      SetVariable("IndexElementalAbsorption", 1)
      half(has(706010) and "Event_ElementalAbsorption2Start" or has(706011) and "Event_ElementalAbsorption3Start" or "Event_ElementalAbsorptionStart", b)
    end,
    function(b)
      if GetVariable("AddDemonSwordModeBlend") == 0 then SetVariable("AddDemonSwordModeBlend", 1); half("Event_DemonSwordStanceStart", b)
      else half("Event_DemonSwordStanceEnd", b) end
    end,
    function(b) NF.view = nil; ResetRequest(); half("Event_PhotoShootStart", b) end,
    false},
  [ULTRA] = {
    function() SetVariable("IndexPileBunker", has(100002) and 2 or has(700510) and 1 or 0); all("W_PileBunkerStart") end,
    function() all("W_DragoonJumpStart") end,
    function() all("W_LongBowSnipeStart") end,
    function() all("W_AllHideStart") end,
    function() all("W_RockWallAttackStart") end,
    function() all("W_LivingDeadStart") end,
    function() all("W_BloodMagicStart") end,
    function() NF.beast_at = NF.time; SetVariable("AddDemonSwordModeBlend", 0); all("W_DemonBeastStart") end,          -- the cursed sword's stance ends here
    function() all("W_JointChainStart") end,
    function() SetVariable("IsBonusUlt", bool(NF.bonus)); all("W_BlinkStakeStart") end}}
NF.start = start
-- The gauge is only emptied at this instant of the move, and by this share (Nightreign's event 1000): interrupted before, it costs nothing
local COST = {[600000] = {1.87, 100}, [600100] = {1.87, 100}, [600200] = {1.87, 100}, [600005] = {0.6, 70}, [605000] = {0.63, 70}, [610000] = {1, 70}, [615000] = {0.27, 70},
              [620000] = {2.87, 100}, [620005] = {0.03, 100}, [630000] = {1.37, 100}, [635000] = {1.37, 100}, [640000] = {1.9, 100}, [650000] = {1.4, 100},
              [660000] = {2.67, 100}, [670000] = {0.6, 0}, [680000] = {2.5, 100}, [690000] = {0, 70}, [695000] = {0, 70}}
local function charge()
  if not NF.due then return end
  local n = env0(9531, 5); local cost = COST[n]
  if cost and env0(9531, 6) >= cost[1] * 1000 then NF.gauge = math.max(0, NF.gauge - cost[2]); NF.due = nil; NF.paid, NF.price = NF.time, cost[2]; NF.boon("ult")
  elseif n < 600000 or n >= 700000 then if NF.time - NF.due > 0.5 then NF.due = nil end end
end
local function cool()
  NF.cooling = NF.time; NF.full_at = math.max(NF.full_at or 0, NF.time) + COOLDOWN[NF.hero]
  if not NF.spare then NF.full_at = NF.time + COOLDOWN[NF.hero]; act0(2002, BASE + 100 + NF.hero) end
end
-- Nightreign holds the recharge of some skills back: the Undertaker's while her trance lasts (PlayerCommonParam, effects 709000 and 709010), the Raider's
-- while he plays the moves of his (animation event 1003)
function NF.hold(dt)
  if NF.spare then if (NF.full_at or 0) > NF.time then NF.full_at = NF.full_at + dt end
  elseif has(BASE + 100 + NF.hero) then NF.full_at = NF.time + COOLDOWN[NF.hero]; act0(2002, BASE + 100 + NF.hero) end
end
-- Ironeye's Marking is paid for as it is sent; when something else takes the hero at that very moment, such as a blow, the dash
-- never starts: the ability is given back
local function unpaid()
  if not NF.dashed then return end
  local n = env0(9531, 5)
  if n >= 520000 and n < 530000 then NF.dashed = nil
  elseif NF.time - NF.dashed > 0.2 then
    NF.dashed = nil; NF.full_at = NF.full_at - COOLDOWN[3]
    if not NF.spare then env0(9516, BASE + 103) end
  end
end
local function spend(a)
  latch[a] = true; NF.last = NF.time; direct(9541, a, 1)
  if a == ULTRA then
    NF.bonus = NF.free()                                                                       -- the one offered by an ally costs nothing
    if NF.bonus then NF.freed = NF.time; NF.boon("ult") elseif dll then NF.due = NF.time else NF.gauge = 0 end
    if NF.hero == 6 then act0(2002, 705010); act0(2002, BASE + 523) end
  elseif COOLDOWN[NF.hero] > 0 and NF.hero ~= 9 and NF.hero ~= 1 and NF.hero ~= 10 then cool(); NF.dashed = dll and NF.hero == 3 and NF.time or nil end          -- Analyse only starts recharging once it has been fired (see each)
end
-- Nor does the claw shot: the press only aims, and the chain leaves when both keys are released. Interrupted before, it costs nothing
local shoot = N.ExecFookShot
function N.ExecFookShot(...)
  local r = shoot(...)
  if r == TRUE and NF.hero == 1 and (NF.mine or not dll) and NF.time - (NF.cooling or -9) > 0.3 then cool() end
  return r
end
function NF.free() return NF.hero == 10 and has(BASE + 362) and NF.time - (NF.freed or -9) > 4.5 end
NF.spend = spend
local summon = N.ExecSummon
-- IsEnableSummonAct picks the move: 0, the call (or dismissal) succeeds; 1, it fails
function N.ExecSummon()
  if on(SPIRITS) then
    if NF.time - (NF.last or -9) < 0.4 or NF.time - (NF.played or -9) < 0.5 then return FALSE end      -- a press is only used once
    local k = env0(1106, ACTION_ARM_L2) == TRUE and 3 or env0(1106, ACTION_ARM_R1) == TRUE and 0 or env0(1106, ACTION_ARM_R2) == TRUE and 1 or env0(1106, ACTION_ARM_L1) == TRUE and 2
    if not k or k == 3 and not NF.spirit then return FALSE end
    local r = TRUE
    if NF.spirit == k then ExecEventHalfBlend(N.Event_NecromanceSummonReturn, GetHalfBlendInfo()) else r = summon() end       -- the same one: it leaves again
    if r == TRUE then NF.played = NF.time; SetVariable("IsEnableSummonAct", bool(NF.spirit ~= k and NF.fell[k])) end
    return r
  end
  if NF.time - (NF.last or -9) < 0.4 or NF.called and NF.time - (NF.last_call or -9) < 6 then return FALSE end
  if env0(1106, ACTION_ARM_L2) == TRUE and not NF.spirit then return FALSE end                                  -- nobody to dismiss
  local r = summon(); if r == TRUE then SetVariable("IsEnableSummonAct", NF.called and 1 or 0) end
  return r
end
local function launch(blend)
  local a = asked(ULTRA) and ULTRA or asked(SKILL) and SKILL
  if not a then return end
  local go = start[a][NF.hero]
  if NF.time - (NF.seized or -9) < 0.1 then for _, k in ipairs({SKILL, ULTRA}) do direct(9541, k, 1) end; return FALSE end      -- in an enemy's grip: nothing comes out, and the press is lost
  if NF.time - (NF.last or -1) < 0.3 then return FALSE end          -- the same press does not cast again
  if a == ULTRA and NF.hero == 10 and NF.bonus and not NF.free() then          -- pressed again during the offered art: it must not cast the hero's own
    local n = env0(9531, 5); if NF.time - NF.freed < 1 or n >= 690000 and n < 700000 then return FALSE end
  end
  if has(102065) or not go or not (a == ULTRA and NF.ult_ready() or a == SKILL and NF.skill_ready()) then ResetRequest(); return FALSE end
  if env0(1001) <= 0 then ResetRequest(); return FALSE end
  g_ComboReset = FALSE; act0(2006, 0)
  if a == ULTRA and NF.hero == 9 then NF.linked = NF.time + 22 end
  if dll and c_Style == HAND_LEFT_BOTH then env0(9542) end          -- otherwise the right weapon is put away, and the skill object with it
  ResetRequest()                                                   -- the trigger the game remembers must not strike, or cast again, right after
  spend(a); go(blend)
  SetAIActionState()
  return TRUE
end
NF.launch = launch
-- Ironeye's bow: Nightreign's rapid shots (R1) and charged shot (R2); holding L1 keeps Elden Ring's aim
local DASH, STEP, BACK = {W_AttackRightLightDash = 1}, {W_AttackRightLightStep = 1}, {W_AttackRightBackstep = 1}
local NEXT = {}
for _, k in ipairs({"Light1", "Light2", "Light3", "Light4", "Heavy1Start", "Heavy2Start"}) do
  local e = N["Event_AttackArrowBothFire" .. k]; if e ~= nil then NEXT[e] = e end
end
local function shoot(r1, r2, blend)
  local hand = c_Style == HAND_LEFT_BOTH and HAND_LEFT or HAND_RIGHT          -- one-handed too, as in Nightreign
  if not hand or env0(225, hand) ~= WEAPON_CATEGORY_ARROW or 0 < env0(1108, ACTION_ARM_L1) then return end
  local light, heavy = env0(1106, ACTION_ARM_R1) == TRUE, env0(1106, ACTION_ARM_R2) == TRUE
  if not light and not heavy or 0 < env0(1108, ACTION_ARM_ACTION) then return end
  if NF.time - (NF.shot or -1) < 0.12 then return FALSE end
  if env0(1001) <= 0 then ResetRequest(); return FALSE end
  NF.shot = NF.time; g_ArrowSlot = 0; act0(2013, 0); g_ComboReset = FALSE; act0(2006, 0)
  if env0(245, 1) == TRUE then ExecEventAllBody("W_NoArrow"); return TRUE end
  SetVariable("NoAmmo", 0)
  if heavy then
    if r2 == "W_AttackRightHeavyDash" then ExecEventAllBody("W_AttackArrowBothFireDashHeavy")
    else ExecEventHalfBlend(NEXT[r2] or N.Event_AttackArrowBothFireHeavy1Start, blend) end
  elseif DASH[r1] then ExecEventAllBody("W_AttackArrowBothFireDash")
  elseif STEP[r1] then ExecEventAllBody("W_AttackArrowBothFireStep")
  elseif BACK[r1] then ExecEventAllBody("W_AttackArrowBothFireBackStep")
  else ExecEventHalfBlend(NEXT[r1] or N.Event_AttackArrowBothFireLight1, blend) end
  SetAIActionState()
  return TRUE
end
-- Elden Ring erases the ordinary presses of a hero who is grabbed; the skill's and the ultimate art's, read by the DLL, would free them
local seized = ThrowDef_onUpdate
function ThrowDef_onUpdate(...) if NF.hero > 0 then NF.seized = NF.time end; return seized(...) end
local attack = ExecAttack
function ExecAttack(r1, r2, l1, l2, b1, b2, is_guard, blend, ...)
  if NF.hero > 0 then
    if GetVariable("AddFookShotBlend") == 1 then return FALSE end
    local r = launch(blend); if r then return r end
    if direct(9540, ULTRA) > 0 and not latch[ULTRA] or direct(9540, SKILL) > 0 and not latch[SKILL] then return FALSE end      -- not ready: neither attack nor guard
    if NF.hero == 3 and is_guard ~= TRUE then r = shoot(r1, r2, blend); if r then return r end end
    if NF.hero == 8 and has(707060) and env0(1106, ACTION_ARM_L2) == TRUE and env0(1108, ACTION_ARM_ACTION) <= 0 and held(SKILL) <= 0 then return NF.sword() end
  end
  return attack(r1, r2, l1, l2, b1, b2, is_guard, blend, ...)
end
-- action + trigger also changes the weapon grip in Elden Ring, before any attack: only action + RB / LB still does
-- while the cursed sword is drawn, as in Nightreign: neither the grip nor the weapon changes, and only the flasks can be used
for _, k in ipairs({"ExecHandChange", "ExecWeaponChange"}) do
  local change = ER[k]
  ER[k] = function(...)
    if NF.hero > 0 and (0 < held(SKILL) or 0 < held(ULTRA) or has(707060)) then return FALSE end
    return change(...)
  end
end
local item = ExecItem
function ExecItem(...)
  if NF.hero == 8 and c_HasActionRequest ~= FALSE and env0(1106, ACTION_ARM_USE_ITEM) == TRUE and has(707060) then
    act0(2024); local kind = env0(231)               -- the kind of item is only known once the request has been taken
    if kind ~= ITEM_DRINK and kind ~= ITEM_DRINK_MP then return FALSE end
  end
  return item(...)
end
-- the weapon art ("Unsheathe" of the katana, for instance) listens to the same key, and comes first: the skill has priority
local stance = ExecArtsStance
function ExecArtsStance(...)
  if NF.hero > 0 and (0 < env0(1108, ACTION_ARM_ACTION) or 0 < held(SKILL) or has(707060)) then return FALSE end
  return stance(...)
end
local request = GetAttackRequest
function N.GetAttackRequest(...)
  if asked(ULTRA) then return NF.ult_ready() and N.ATTACK_REQUEST_ULTRA or ATTACK_REQUEST_INVALID end
  if asked(SKILL) then return NF.skill_ready() and N.ATTACK_REQUEST_SKILL or ATTACK_REQUEST_INVALID end
  return request(...)
end

setmetatable(N, {__index = ER, __newindex = ER})   -- from now on, the script's variables stay shared

---- 3b. movement: sprint, wall jump, climbing, falling -------------------------------------------------------
local function steel() return NF.hero == 2 and has(701530) end          -- the Guardian behind his planted shield, see part 4
local function runs() return NF.hero > 0 and on(SPRINT) and c_IsStealth ~= TRUE and not NF.beast end
function GetVariable(k)          -- Elden Ring only knows three gaits: for its functions, sprinting is running fast
  local v = read(k); if v == 3 and k == "MoveSpeedIndex" then return 2 end; if k == "MoveSpeedLevel" then return NF.tilt(v) end; return v
end
for k, theirs in pairs(pace) do
  local ours = ER[k]
  ER[k] = function(...) if runs() and (k == "SpeedUpdate" or read("MoveSpeedIndex") == 3) or k == "SpeedUpdate" and steel() then return theirs(...) end; return ours(...) end
end
-- The Undertaker's trance: as soon as she runs, she runs fast, without a key. Nightreign reads it from a mark of its running animations (effect 5030), that
-- Elden Ring's do not carry
do local stride = ER.SpeedUpdate
function ER.SpeedUpdate(...)
  stride(...)
  if NF.hero == 10 and (has(709000) or has(709010)) and read("MoveSpeedIndex") == 1 and N.SetSlowFeet() ~= TRUE then act0(2018); SetVariable("MoveSpeedIndex", 2) end
end end
-- Out of the claw shot, the hero leaps, and lands sprinting; a jump made while sprinting lands sprinting too
local fire = hkbFireEvent
-- Spiritsprings: a jump made in the stream takes off as in Nightreign, whatever the pace. Its animations rise 31, 47, 61 or 77 m;
-- a few of Elden Ring's streams, made for Torrent, go higher: the next one (110 m) is for them
local RISES = {{3000, 0}, {4500, 1}, {6000, 2}, {7500, 3}, {1e9, 5}}
local SOARS = "SuperJump Selector"
-- Landings, by the height of the fall, as in Nightreign: the heavy one starts at 8 m, without Elden Ring's middle one from 4 m, which stopped the hero.
-- On the move there is no heavy one: the hero rolls, or keeps sprinting, with a roll beyond 10 m
local LANDING = {W_Jump_Land_To_Dash = true, W_Jump_Land_To_Run = true, W_Jump_Land_N = true, W_Jump_Land_F = true, W_Jump_Land_D = true, W_Land = true}
local landing
do                                                       -- (a script holds 200 local variables at most)
local HIGH, ROLLED, LIFTED = 8, 10, 1.5
local land, fall = GetLandIndex, FallCommonFunction
function GetLandIndex(height, jump, ...)
  if NF.hero > 0 and not NF.beast and height <= HIGH then return jump == TRUE and height > 0 and LAND_JUMP or LAND_DEFAULT end
  return land(height, jump, ...)
end
function FallCommonFunction(deadly, jump, ...) NF.plain = jump ~= TRUE; local r = fall(deadly, jump, ...); NF.plain = nil; return r end
function landing(e)                                      -- true: the hero rolls, the event is not needed any more
  local speed = GetVariable("MoveSpeedLevel"); if NF.beast or speed <= 0.6 or GetVariable("JumpAttackForm") ~= 0 or N.SetSlowFeet() == TRUE then return false, e end
  local height = env0(224) / 100
  if runs() and (NF.vault or speed > 1.1 and read("MoveSpeedIndex") == 3) then
    SetVariable("MoveSpeedIndex", 3); SetVariable("LandIndex2", height > ROLLED and N.LAND_ROLLING or height > LIFTED and not NF.plain and N.LAND_SPEEDUP or LAND_DEFAULT)
    return false, "W_Jump_Land_To_Sprint"
  end
  if height > HIGH then if tumble(FALSE, N.ESTEP_LAND, FALSE) == TRUE then return true end end
  return false, e
end
end
function hkbFireEvent(e)
  if NF.hero > 0 and LANDING[e] then local rolls, other = landing(e); if rolls then return end; return fire(other) end
  if NF.hero > 0 and type(e) == "string" and string.sub(e, 1, 7) == "W_Jump_" then
    if NF.stream and e ~= "W_Jump_Overweight" and e ~= "W_Jump_Loop" and not string.find(e, "Land") then
      for _, r in ipairs(RISES) do if NF.stream <= r[1] then SetVariable("IndexSuperJump", r[2]); break end end
      e = "W_SuperJump"; NF.vault = nil
    elseif e == "W_Jump_Loop" and IsNodeActive(SOARS) == TRUE then e = "W_SuperJumpLoop"
    elseif not string.find(e, "Land") and e ~= "W_Jump_Loop" then
      if NF.vaulting and e ~= "W_Jump_Overweight" then
        if e ~= "W_Jump_F" then SetVariable("JumpDirection", 0); SetVariable("JumpAngle", 0) end
        e = "W_Jump_FookShot"
      end
      -- just after a landing, a roll or the first step of a sprint, Elden Ring does not count the hero as running and asks for the plain jump
      if e == "W_Jump_D" and read("MoveSpeedIndex") == 3 or e == "W_Jump_F" and runs() and (IsNodeActive("Jump_Land_To_Sprint_Height_Selector") == TRUE
         or IsNodeActive("SprintStart_Selector") == TRUE or IsNodeActive("Rolling_To_Sprint_Selector") == TRUE) then e = "W_Jump_S" end
      NF.vault = e == "W_Jump_FookShot" or e == "W_Jump_S"
    end
  end
  return fire(e)
end
function Jump_S_onUpdate() return Jump_D_onUpdate() end
local jump = ExecJump
function ExecJump(...)
  local height = NF.hero > 0 and not NF.beast and env0(366) or 0
  if height > 0 then NF.stream = height; local r = jump(...); NF.stream = nil; return r end
  if NF.hero ~= 1 or not has(700511) then return jump(...) end
  SetVariable("JumpFookShotVariation", 0); NF.vaulting = true; local r = jump(...); NF.vaulting = nil; return r
end
local MOVING = {"NewJump LayerGenerator", "Fall_SM", "Move_Upper Selector", "HandChange_Upper_SM", "WeaponChange_Upper_SM", "Sprint180_CMSG", "Rolling_To_Sprint_Selector",
                "SprintStart_Selector", "Jump_Land_To_Sprint_Height_Selector", "FookShotFire_CMSG00", "FookShotMove_CMSG", "FookShotMoveBreak_CMSG", "FookShotPull_CMSG",
                "AirFookShotFire_CMSG", "AirFookShotMove_CMSG", "AirFookShotMove_Land_CMSG", "AirFookShotPull_CMSG", "DragoonJumpStart_CMSG"}
local function pacing()
  if read("MoveSpeedIndex") ~= 3 then return end
  local still = not runs() or GetVariable("MoveSpeedLevel") == 0
  if not still then still = true; for _, n in ipairs(MOVING) do if IsNodeActive(n) == TRUE then still = false; break end end end
  if still then SetVariable("MoveSpeedIndex", 0) end
end
rawset(N, "ISENABLE_WALLJUMP", nil); ISENABLE_WALLJUMP = TRUE      -- a single copy: otherwise the wall kick would only be reset once per session
-- swamps and water: the stride stays that of dry land
local weigh, sinking = SetWeightIndex, env
local function dry(id, a, ...) if id == 1116 and (a == 4100 or a == 4101) then return FALSE end; return sinking(id, a, ...) end
function SetWeightIndex(...)
  if not runs() then return weigh(...) end
  sinking = env; env = dry; weigh(...); env = sinking
end
-- heavy load does not exist in Nightreign: only overload and slowdowns prevent climbing
rawset(N, "SetWeightIndex", function()     -- N.x = ... would write into Elden Ring's script
  SetWeightIndex()
  local stuck = math.mod(env0(257), 20) == WEIGHT_OVERWEIGHT or N.SetSlowFeet() == TRUE
  SetVariable("EvasionWeightIndex", stuck and EVASION_WEIGHT_INDEX_HEAVY or EVASION_WEIGHT_INDEX_LIGHT)
end)
local GRIP = {"W_Climb_Low_Start", "W_Climb_Middle_Start", "W_Climb_High_Start"}
local LEAP, WALLED = 0.4, {"WallJumpReady", "WallJumpStart", "WallJumpCancelEarly", "WallJumpCancelLate"}
local function climb(falling)   -- in mid-air: kick off a wall to go higher, or grab a ledge
  if NF.hero == 0 or not on(CLIMB) or NF.beast or ISENABLE_WALLJUMP ~= TRUE or GetVariable("JumpAttackForm") ~= 0 then return end
  local now = NF.time or 0; if now - (NF.aloft or -9) > 0.2 then NF.leapt, NF.up, NF.again = now, false, -9 end; NF.aloft = now
  -- in mid-air, Elden Ring no longer passes the jump request on: the second press is read on the key itself, and kept for a short while
  if env0(1108, 6) <= 0 then NF.up = true elseif NF.up then NF.up, NF.again = false, now end
  NF.kick = now - NF.again < 0.3; local kicked = N.ExecWallJump() == TRUE; NF.kick = nil
  if kicked then NF.again = -9; return true end
  -- as in Nightreign: no grabbing before 0.4 s of jump, nor during a wall kick, which has its own moments (WallJumpStart_onUpdate)
  if not falling and now - NF.leapt < LEAP then return end
  for _, n in ipairs(WALLED) do if IsNodeActive(n) == TRUE then return end end
  N.SetWeightIndex()
  if GetVariable("EvasionWeightIndex") == EVASION_WEIGHT_INDEX_HEAVY or GetVariable("MoveSpeedLevel") < 0.6 or math.abs(engine_variable("TurnAngle")) >= 50 then return end
  local k = env0(9520)
  if k > 0 then hkbFireEvent(GRIP[k]); ISENABLE_WALLJUMP = FALSE; return true end
end
NF.climb = climb
for _, k in ipairs({"Climb_Middle_End_onUpdate", "Climb_High_End_onUpdate"}) do      -- the DLL still holds the body while they pull themselves up
  local old = rawget(ER, k); ER[k] = function(...) env0(9521); return old(...) end
end
-- Another player: their gait does not come through the network, only their position changes. Otherwise they run at that speed while sliding.
local FAST, SLOW = 7.6, 6.9                       -- m/s: above it they sprint, below it they run
local function follow()
  local pace = read("MoveSpeedIndex"); if not runs() then return end
  local v = env0(9533) / 100
  if (pace == 1 or pace == 2) and v > FAST then SetVariable("MoveSpeedIndex", 3) elseif pace == 3 and v < SLOW then SetVariable("MoveSpeedIndex", 2) end
end
local jumping, looping = JumpCommonFunction, Jump_Loop_onUpdate
function JumpCommonFunction(...) if IsNodeActive(SOARS) ~= TRUE and climb() then return TRUE end; return jumping(...) end
function Jump_Loop_onUpdate(...) if climb(true) then return end; return looping(...) end
local gliding = SuperJumpLoop_onUpdate
function SuperJumpLoop_onUpdate(...) if climb(true) then return end; return gliding(...) end
-- carried by a stream, the hero goes where the stick points, as in Nightreign (native/src/allies.rs); in any other fall it pushes them a little
local function soaring()
  local up = NF.hero > 0 and (IsNodeActive(SOARS) == TRUE or IsNodeActive("SuperJumpLoop_CMSG") == TRUE)
  if up then NF.soared = NF.time end                    -- until the landing is over, no fall damage even if the player asked for it: Torrent has none either
  if NF.hero > 0 and not NF.beast and dll and NF.mine then
    env0(up and 9557 or 9558, math.floor(GetVariable("MoveSpeedLevel") * 100), math.floor(env0(407)))
  end
end

---- 4. what is special about each hero ------------------------------------------------------------------------
-- dodges: Nightreign's selector, with the same conditions
local GUARD = "Guard_Upper LayerGenerator"
local function variation()
  local h = NF.hero
  if h == 7 and has(1800200) then return 8 end
  if h == 2 and N.IsEnableHighGuard() == TRUE and IsGuard() == TRUE then return 6 end
  if GetVariable("EvasionWeightIndex") == EVASION_WEIGHT_INDEX_HEAVY or GetVariable("EvasionWeightIndex") == EVASION_WEIGHT_INDEX_OVERWEIGHT then return 0 end
  if h == 1 then return IsNodeActive("FookShotMove_CMSG") == TRUE and 3 or 0 end
  if h == 8 then return has(707060) and 9 or 0 end
  if h == 10 then return (has(709000) or has(709010)) and 11 or 0 end
  return ({[2] = 1, [4] = 2, [7] = 4, [9] = 10})[h] or 0
end
local evasion = ExecEvasion
function ExecEvasion(limit, step, ...)
  if step == N.ESTEP_LAND then return tumble(limit, step, ...) end          -- asked by Nightreign's landings (spiritsprings)
  if NF.hero > 0 then
    -- clicking the stick while running sprints; when standing still, you crouch as in Elden Ring
    if on(SPRINT) and c_IsStealth ~= TRUE and env0(1106, ACTION_ARM_L3) == TRUE and GetVariable("MoveSpeedLevel") > 0 then return FALSE end
    SetWeightIndex(); local was = read("RollingVariationIndex")
    SetVariable("RollingVariationIndex", variation())
    local r = evasion(limit, step, ...); if r ~= TRUE then SetVariable("RollingVariationIndex", was) end
    return r
  end
  return evasion(limit, step, ...)
end

-- Guardian, Steel Guard: the dodge made with the shield up plants him behind it, until the guard is lowered. The moves of that stance keep
-- effect 701530 going; Nightreign's poses come after Elden Ring's in the same selectors (skillgraph.heavy)
-- those of the cursed sword's guard come next
local STEEL = {IndexGuardStyle = 5, IndexGuard = 5, IndexAttackWhileGuard = 4}
local write = SetVariable
function SetVariable(k, v)
  if NF.hero == 2 and STEEL[k] and has(701530) then v = STEEL[k] elseif k == "IndexGuardStyle" and NF.hero == 8 and has(707060) then v = 6 end
  return write(k, v)
end
local gait = SetMoveType
function SetMoveType()                               -- slow steps behind the shield
  if steel() then SetVariable("MoveType", 1); SetVariable("StanceMoveType", 6)
  elseif NF.hero == 8 and has(707060) then SetVariable("MoveType", 1); SetVariable("StanceMoveType", 7) else return gait() end
end
local turn = ExecQuickTurn
function ExecQuickTurn(...) if steel() then return FALSE end; return turn(...) end
for _, k in ipairs({"Rolling_onUpdate", "Rolling_Selftrans_onUpdate"}) do
  local rolling = ER[k]
  ER[k] = function(...)
    if not steel() or GetVariable("RollingVariationIndex") ~= 6 then return rolling(...) end
    act0(129, TRUE); SetThrowAtkInvalid(); SetEnableAimMode(); SetVariable("IndexGuardStyle", 5)
    act0(9000, "Guard_Activate ( ) "); SetGuardHand(c_Style == HAND_RIGHT_BOTH and HAND_RIGHT or HAND_LEFT)
    if EvasionCommonFunction(FALL_TYPE_DEFAULT, "W_AttackRightLight1", "W_AttackRightHeavy1Start", "W_AttackLeftLight1", "W_AttackLeftHeavy1", "W_AttackBothLight1",
                             "W_AttackBothHeavy1Start", QUICKTYPE_ROLLING) == TRUE then return end
    if env0(339, 1) == TRUE or env0(301, 0) == TRUE then ExecEventHalfBlend(Event_GuardOn, (GetHalfBlendInfo())) end
  end
end
-- Nightreign's halberds strike from behind the shield, like the spears
local wanted = GetAttackRequest
function GetAttackRequest(is_guard, ...)
  local r = wanted(is_guard, ...)
  if r == ATTACK_REQUEST_RIGHT_LIGHT and NF.hero == 2 and (is_guard == TRUE or steel()) and 0 < env0(1108, ACTION_ARM_L1)
     and GetEquipType(HAND_RIGHT, WEAPON_CATEGORY_HALBERD) == TRUE then return ATTACK_REQUEST_ATTACK_WHILE_GUARD end
  return r
end

-- Wylder, Sixth Sense: the killing blow is dodged with a roll; Undertaker, enhanced trance: every blow is
local FATAL, TRANCE = 7, 12                           -- RollingVariationIndex of these rolls
function NF.whole() return math.max(NF.life1 or 1, NF.life2 or 1, NF.life3 or 1) end     -- health before the hit: that of the last frames
local function dodge(kind)
  env0(9527, NF.whole()); ResetRequest()
  local side = env0(222)                              -- left, right, front, back: roll the opposite way
  SetVariable("EvasionWeightIndex", 0); SetVariable("RollingDirectionIndex_SelfTrans", 1)
  SetVariable("RollingDirectionIndex", 3 - math.max(0, math.min(3, side))); SetVariable("RollingVariationIndex", kind)
  ExecEventAllBody("W_Rolling"); return TRUE
end
-- Raider: during Retaliate, hits taken do not knock them down and charge the enhanced version
local WEIGHT = {[DAMAGE_LEVEL_NONE] = 3, [DAMAGE_LEVEL_MINIMUM] = 3, [DAMAGE_LEVEL_SMALL] = 5, [DAMAGE_LEVEL_MIDDLE] = 15, [DAMAGE_LEVEL_LARGE] = 20, [DAMAGE_LEVEL_PUSH] = 20}
local damage = ExecDamage
function ExecDamage(...)
  if NF.beast then return FALSE end                  -- the beast does not flinch
  if NF.down then return FALSE end
  if NF.mine and NF.hero == 1 and not NF.saved and env0(1000) <= 1 then NF.saved = true; NF.spared_at = NF.time; give(BASE + 333); return dodge(FATAL) end
  if NF.mine and NF.hero == 10 and NF.trance and NF.better and env0(1000) < NF.whole() and env0(256) == TRUE then return dodge(TRANCE) end
  -- Scholar, full dial on themselves: the hit does nothing, not even a flinch; the DLL sends it back as a wave (native/src/powers.rs, parry)
  if NF.hero == 9 then
    if has(708050) or has(708052) then NF.shield = NF.time end
    if NF.time - (NF.shield or -1) < 0.2 then return FALSE end
  end
  if NF.hero == 5 and has(103020) then
    local level = env0(236)
    if env0(256) == TRUE or level ~= DAMAGE_LEVEL_NONE then
      NF.power = NF.power + (WEIGHT[level] or 30)
      if NF.power >= 100 and not has(704011) then give(704011) end
      NF.boon("struck")
      SetVariable("AddDamageSmashAttackStance_Blend", 1); ExecEventNoReset("W_AddDamageSmashAttackStance")
      return FALSE
    end
  end
  return damage(...)
end

-- Executor: in the cursed sword stance, the guard deflects; each parry earns 5, 15 or 20 points depending on the hit, and the blade reveals itself at 50
local engine, clenched = env, nil
local function drawn() return NF.hero == 8 and engine(1116, 707060) == TRUE end
function env(id, a, ...)
  -- fall height: the game script kills beyond 20 m on landing, and 60 m in the air; 19 m give the heaviest landing
  -- a bottomless pit (NF.pit) kills at once: the hero has fallen far enough, and nothing softens the fall any more
  if id == 224 and NF.hero > 0 and (not on(FALL) or NF.time - (NF.soared or -9) < 1) then return NF.pit and 6100 or math.min(engine(id), 1900) end
  if id == 305 and a == 266 and NF.pit then return FALSE end
  -- cursed sword: a blow that would break the guard is parried like the others, as the heaviest
  if (id == 202 or id == 237) and drawn() and engine(1116, 707000) == TRUE and engine(202) == DAMAGE_TYPE_GUARDBREAK then return id == 202 and DAMAGE_TYPE_GUARDED or 4 end
  if a == nil then return engine(id) end
  -- cursed sword: a parry is perfect during effect 707000, a third of a second at each guard, as in Nightreign. Elden Ring's window for the Deflecting
  -- Hardtear is shorter, shrinks when the guard is repeated, and lets a quarter of the damage through
  if id == 1116 and (a == 102000 or a == 102001 or a == 102011 or a == 102013 or a == 102015) and drawn() then return a == 102001 and engine(1116, 707000) or FALSE end
  if clenched and a == ACTION_ARM_L1 and (id == 1106 or id == 1107 or id == 1108) then return id == 1108 and clenched or FALSE end
  return engine(id, a, ...)
end
local parry = SetJustGuardSucceedEffect
function SetJustGuardSucceedEffect(...)
  if drawn() then NF.gauge = NF.gauge + 5; return end                  -- 50 points out of 1000 (effect 708053); without the Hardtear's stronger counterattack
  return parry(...)
end
-- the guard is raised for half a second at least, even if the button is released at once, and only comes back after (effect 707010)
local guard = GuardCommonFunction
function GuardCommonFunction(ending, ...)
  if not (drawn() or NF.hero == 8 and has(707065)) or not has(707010) then return guard(ending, ...) end
  clenched = ending == TRUE and 0 or 1; local ok, r = pcall(guard, ending, ...); clenched = nil
  if not ok then error(r, 0) end
  return r
end
-- pressing again parries at once, even out of the parry before
local again = ExecGuardOnCancelTiming
function ExecGuardOnCancelTiming(condition, blend, ...)
  if drawn() and env0(1106, ACTION_ARM_L1) == TRUE and ExecGuard(Event_GuardStart, blend) == TRUE then return TRUE end
  return again(condition, blend, ...)
end
function NF.sword()
  local shown = has(707051)      -- blade revealed, or still sealed: weaker strike
  SetVariable("IndexDemonSwordArts", shown and 0 or 1); if shown then NF.parries = 0 end; g_ComboReset = FALSE; act0(2006, 0); ExecEventAllBody("W_DemonSwordArts"); SetAIActionState(); return TRUE
end
local fire = ExecEventAllBody
function ExecEventAllBody(event, ...)
  if NF.hero == 8 and string.sub(event, 1, 13) == "W_GuardDamage" and has(707060) then
    -- parried while the sword goes back to its sheath, or strikes: the movement goes on
    if IsNodeActive("DemonSwordStanceEnd_CMSG00") == TRUE or IsNodeActive("DemonSwordArts Selector") == TRUE then
      give(707053); SetVariable("AddDamageGuardBlend", 1); return ExecEventNoReset("W_AddDamageJustGuardStartFront")
    end
    local side = env0(1119); SetVariable("IndexGuard", 4); SetVariable("IndexGuardDirection", side == 3 and 1 or side == 4 and 2 or 0)
  end
  return fire(event, ...)
end
local EDGE, met = {[707053] = 5, [707055] = 15, [707056] = 20}, {}      -- set by the parry moves
local function edge()
  for id, points in pairs(EDGE) do
    local on = has(id)
    if on and not met[id] and not has(707051) then
      NF.parries = NF.parries + points
      if NF.parries >= 50 then NF.parries = 0; give(707051); NF.boon("reveal") end
    end
    met[id] = on
  end
end
local AILMENTS = {2, 5, 6, 116, 260, 436, 437}      -- poison, rot, bleed, blight, frostbite, sleep, madness
local function tenacity()
  local sick = false
  for _, k in ipairs(AILMENTS) do if env0(305, k) == TRUE then sick = true end end
  if NF.sick and not sick then give(BASE + 380); NF.boon("ability") end
  NF.sick = sick
end

-- Recluse: absorbs one element per use; at the third, the next use casts the matching cocktail
local ABSORB = {706001, 706000, 706002, 706003}         -- magic, fire, lightning, holy
local function key(list) local t = {list[1], list[2], list[3]}; table.sort(t); return t[1] * 100 + t[2] * 10 + t[3] end
local MIX = {[222] = 0, [111] = 1, [333] = 2, [444] = 3, [112] = 4, [122] = 4, [223] = 5, [233] = 5, [224] = 6, [244] = 6, [113] = 7, [133] = 7, [114] = 8, [144] = 8,
             [334] = 9, [344] = 9, [123] = 10, [124] = 11, [234] = 12, [134] = 13}
function NF.cocktail()
  local k = MIX[key(NF.elements)]; NF.elements = {}; NF.cast = k
  ExecEventAllBody(string.format("W_NfCast%02d", k))
end
for k = 0, 13 do ER[string.format("NfCast%02d_onUpdate", k)] = function() N.BloodMagicStart_onUpdate() end end
local finish = ElementalAbsorptionFinish_Upper_onActivate
function ElementalAbsorptionFinish_Upper_onActivate(...)
  if NF.absorb and #NF.elements < 3 then
    NF.absorb = false; local e = dll and env0(9508, 1) or math.random(1, 4)          -- the trace left on the enemy by the last elemental damage
    if e > 0 then NF.elements[#NF.elements + 1] = e; give(ABSORB[e]); NF.boon("absorb", e) end
  end
  if finish then return finish(...) end
end
local function residues()
  for k = 1, 3 do
    local e = NF.elements[k]
    if e and not (dll and on(GAUGE)) then keep(BASE + 390 + 10 * k + e)
    else for j = 1, 4 do if has(BASE + 390 + 10 * k + j) then give(BASE + 203 + k); break end end end
  end
end

-- Undertaker: the trance lasts 15 s; enhanced, it lives on the ultimate gauge
local function trance(dt)
  local before = GetVariable("AddTranceBlend"); local was = GetVariable("IndexTranceBlend")
  N.ExecChangeTranceBlend(); N.ExecTrance()
  if before == 0 and GetVariable("AddTranceBlend") == 1 then spend(SKILL) end
  if before == 1 and was == 3 and GetVariable("IndexTranceBlend") == 0 then
    NF.better = GetVariable("IsEnhanceTrance") == 1; NF.trance = NF.better and 15 or 8; NF.full = NF.gauge; NF.chain = 0; cool()
    NF.spared = NF.better and NF.free(); if NF.spared then NF.freed = NF.time end          -- offered by an ally: the gauge stays as it is
    give(NF.better and 709010 or 709000); give(NF.better and BASE + 392 or BASE + 391)
  end
  if not NF.trance then return end
  local stop = N.ExecTranceEnd() == TRUE
  NF.hold(dt); NF.trance = NF.trance - dt; stop = stop or NF.trance <= 0
  if NF.better then if not NF.spared then NF.gauge = NF.full * math.max(0, NF.trance) / 15 end; undying() end
  if stop or env0(1000) <= 0 then
    if NF.better and not NF.spared then NF.gauge = 0 end; NF.trance = nil; give(NF.better and 709011 or 709001); give(BASE + 204); give(BASE + 205); SetVariable("AddTranceBlend", 0)
  end
end

-- Confluence: an ally's ultimate art, or a grab dodged, enables the Undertaker's, once, within four seconds
local ready = NF.ult_ready
function NF.ult_ready() return ready() or NF.free() end

local function landed()                              -- a hit just landed
  if not NF.mine then NF.gauge = NF.gauge + 1.2 end; table.insert(NF.hits, 1, NF.time); NF.hits[7] = nil; NF.boon("hit")
  if NF.trance then NF.chain = NF.chain + 1; if NF.chain == 4 then give(BASE + 393) end end
end

-- Revenant: a single family member at a time; calling another dismisses the first. A spirit's identifier is that of its
-- ash; its last digit is its reinforcement level, which follows the hero's.
local WHOLE = 60                                     -- seconds to regain full health when not summoned, or half of it if they fell
NF.life = {[0] = 1000, 1000, 1000}                   -- everyone's health, in thousandths; it rises as long as they are not summoned
local function heal(dt)
  for k = 0, 2 do
    if NF.spirit == k then
      local now = env0(9505)
      if now >= 0 then
        if NF.fresh == true then NF.fresh = NF.time + 1.5; env0(9548) end              -- it appears next to the locked target
        if NF.fresh and NF.time < NF.fresh and now > 0 then env0(9506, math.max(1, math.floor(NF.life[k])))      -- the game gives it all its health back while settling it: insist
        else NF.fresh = nil; NF.life[k] = now; if now == 0 then NF.fell[k] = true end end
      end
    else
      NF.life[k] = math.min(1000, NF.life[k] + dt * (NF.fell[k] and 500 or 1000) / WHOLE); if NF.life[k] >= 500 then NF.fell[k] = nil end
    end
  end
end
local function dismiss()                             -- without a spirit present, the same request would summon one
  if NF.spirit and env0(9503) ~= 0 then env0(9504, NF.sent) end; NF.spirit = nil
end
local function kin() return NF.hero == 6 and on(SPIRITS) and NF.spirit and not NF.fell[NF.spirit] end
local function rally()                               -- the spirit joins a downed hero and revives them by hitting
  if not kin() or NF.fresh or NF.clock < (NF.watched or 0) then return end
  NF.watched = NF.clock + 0.25
  local blow = NF.clock > (NF.strikes or 0)
  if env0(9547, (NF.down and 1 or 0) + (blow and 2 or 0)) == 2 and blow then NF.strikes = NF.clock + 2.2 end
end
local function family_effect(k) return 270000 + 1000 * k + math.max(0, math.min(10, math.floor((env0(9515) - 1) / 12))) end
function NF.family()
  if NF.lost then return end                         -- see fated()
  local gesture
  for k = 0, 2 do
    if IsNodeActive("NecromanceSummon" .. (k + 1) .. "_CMSG00") == TRUE then
      gesture = true
      if NF.calling ~= k then
        NF.calling = k; NF.call_at = NF.time
        if NF.spirit and NF.spirit ~= k then dismiss() end
      end
      if NF.call_at and NF.time - NF.call_at > 0.57 then NF.call_at = nil; NF.want = k; NF.asked = nil end
    end
  end
  if not gesture then NF.calling, NF.call_at = nil end                                     -- a single call per move; interrupted, it counts for nothing
  if NF.spirit and IsNodeActive("NecromanceSummonReturn_CMSG00") == TRUE then dismiss() end
  if NF.want and env0(9503) == 0 then
    NF.asked = NF.asked or NF.time
    if env0(9504, family_effect(NF.want)) == 1 then NF.spirit, NF.want, NF.came = NF.want, nil, NF.time; NF.fresh = true; NF.sent = family_effect(NF.spirit)
    elseif NF.time - NF.asked > 1.5 then NF.want = nil end                                 -- no room: the call fails as with an ash
  elseif NF.spirit and NF.time - NF.came > 4 and env0(9503) == 0 then NF.spirit = nil; NF.calling = nil end
  rally()
end

-- Downed hero. As long as an ally is standing, a hero without health crawls instead of dying, and their allies revive them by hitting them. Alone, or
-- if everyone is down, you die as in Elden Ring. An effect given to other players never reaches them: each computer only
-- takes care of its own hero, and the DLL watches what the others do (native/src/allies.rs).
-- The fall depends on the hit taken, as in Nightreign. DamageState is only 0, or 4 for fire: 1 to 3 are its real deaths,
-- whose animation empties the health and shows "YOU DIED".
local BLOWS = {[4] = 2, [7] = 2, [6] = 4, [9] = 7}      -- very strong or small blast, launch, upwards
local function collapse()
  local kind, state, element = 0, 0, env0(285)
  if element == 25 then kind = 10
  elseif env0(265) == TRUE then kind = 3
  elseif BLOWS[env0(236)] then kind = BLOWS[env0(236)]
  elseif element == DAMAGE_ELEMENT_POISON or element == DAMAGE_ELEMENT_BLIGHT then kind = 8
  elseif element == DAMAGE_ELEMENT_FIRE then state = 4 end
  SetVariable("IndexNearDeath", kind); SetVariable("DamageState", state); SetVariable("DamageDirection", env0(222)); ExecEventAllBody("W_NearDeathStart")
end
-- the first fight against the Grafted Scion is meant to be lost: the game's cutscene takes over, without a downed hero nor spirits
local function fated()
  if env0(9551) ~= 1 then NF.lost = nil; return end
  NF.down, NF.dying, NF.dead = nil, nil, nil; NF.lost = env0(1000) <= 1
  if NF.lost then NF.want = nil; dismiss() end
  return true
end
-- Nightreign's near-death gauge (the same values in native/src/rescue.rs): points to strike off at each fall, points that come back per second once
-- nobody has struck for 3.5 s, seconds to be revived (none during a boss fight, and they stop while someone strikes). Three minutes standing: one fall less.
local TOTAL, REFILL, HOLD = {40, 90, 240}, {2, 9, 36}, 15
local function rescue(dt, blessed)
  -- Really dead: nothing brings the hero back but the game itself (site of grace, Seamless Co-op). Without this, a body without health passed
  -- for a hero who had just been downed: the whole thing started over, and those who emptied the gauge only healed a dead hero.
  if NF.dead then
    if env0(1000) <= 1 then NF.dead = NF.time; return elseif NF.time - NF.dead < 1 then return end     -- alive again for a second
    NF.dead, NF.falls = nil, nil
  end
  if env0(1000) <= 0 then NF.down, NF.dying, NF.dead = nil, nil, NF.time; return end
  -- The end of the time: the blow is given again until it works, the protection against death taking up to 1.5 s to fade
  if NF.dying then
    if env0(1000) > 1 then NF.dying = nil elseif NF.time > NF.dying then NF.dying = NF.time + 0.5; give(BASE + 332) end
    return
  end
  if NF.down then
    local most, calm = TOTAL[NF.falls or 1], NF.time - NF.struck > 3.5
    -- A roll or another move asked for on the same frame takes the place of the fall: the hero, held to be on the ground, stood there invincible with a single
    -- health point, and nobody could see them fall. The fall is asked for again until it comes
    if env0(9531, 11) == 1 then NF.laid = NF.time elseif NF.time - (NF.laid or 0) > 0.4 then NF.laid = NF.time; collapse() end
    undying(); NF.endless = env0(9554) == 1; if not NF.endless and (calm or NF.need >= most) then NF.left = NF.left - dt end
    if NF.allies > 0 or kin() then NF.alone = 0 else NF.alone = (NF.alone or 0) + dt end        -- an ally may be missing for an instant (loading, spirit moved)
    if NF.alone > 1.5 then NF.left = 0 end
    local blows = env0(9531, 1)
    if blows > 0 then NF.struck = NF.time
    elseif NF.need > 0 and calm then NF.need = math.min(most, NF.need + REFILL[NF.falls or 1] * dt) end                 -- without help, the gauge rises again
    NF.need = math.max(0, NF.need - blows)
    if blessed or env0(9553) == 1 then NF.need = 0 end                         -- Immortal March: the Revenant revives her allies at once; so does a boss's defeat
    if dll and NF.need > 0 then keep(BASE + 700 + 10 * NF.falls + math.max(1, math.min(9, math.ceil(9 * NF.need / most)))) end                  -- the others see the same gauge (native/src/rescue.rs)
    if IsNodeActive("NearDeathEnd_CMSG") == TRUE then NF.down = nil; NF.dying = NF.time
    elseif IsNodeActive("NearDeathRevival_CMSG") == TRUE then NF.down = nil; NF.stood = NF.time; give(BASE + 331)
    elseif env0(1000) > 1 then env0(9527, 1) end                               -- nothing heals someone on the ground: the others would take them for standing
    return
  end
  if (NF.falls or 0) > 0 and NF.time - (NF.stood or NF.time) > 180 then NF.falls = NF.falls - 1; NF.stood = NF.time end
  local immortal = has(705000) or has(705010)
  if immortal and env0(1000) <= 1 then env0(9527, 2) end                         -- safe: the next hit, once the effect is over, will down them
  if NF.hero == 1 and env0(1000) <= 1 and (not NF.saved or NF.time - (NF.spared_at or -9) < 0.5) then undying(); return end      -- Sixth Sense comes before the fall
  if NF.allies > 0 or kin() then                                                -- her spirit is enough to revive the Revenant
    if env0(1000) <= 1 and not immortal and not NF.beast then
      NF.falls = math.min(3, (NF.falls or 0) + 1); NF.down, NF.need, NF.left, NF.struck = true, TOTAL[NF.falls], HOLD, NF.time; NF.alone = 0; NF.laid = NF.time; env0(9531, 1)
      collapse(); return
    end
    undying()
  end
end
-- What an ally's art brings to this computer's hero
local PACT, HEIR = BASE + 623, BASE + 632            -- relics of the Revenant and the Scholar
local function gifts()
  local h, march = NF.hero, env0(9531, 3) > 0
  if march and not NF.down then give(705000); give(BASE + 331) end                                  -- Immortal March
  if h == 10 and env0(9531, 2) > 0 then                                                             -- Confluence
    if NF.paid and NF.time - NF.paid < 1.5 then          -- both arts at once: the ally's is seen a little late, hers was the offered one
      NF.gauge = math.min(100, NF.gauge + NF.price); NF.paid = nil; NF.freed = NF.time; NF.bonus = true
    else give(BASE + 362) end
  end
  if h == 10 and not NF.down and env0(9531, 4) > 0 then give(BASE + 362) end
  if on(RELICS) then
    if env0(9531, 9, PACT) > 0 then give(7031202) end                                               -- allies' relics
    if env0(9531, 9, HEIR) > 0 then give(7036301) end
  end
  return march
end
local LYING = {"NearDeathIdle_CMSG", "NearDeathMove_CMSG", "NearDeathStart_CMSG", "NearDeathRevival_CMSG", "NearDeathEnd_CMSG"}
local function lying() for _, n in ipairs(LYING) do if IsNodeActive(n) == TRUE then return true end end end

---- 4b. relics, grail, armor (tools/relics.py) ---------------------------------------------------------
-- A held effect is permanent: set when missing, removed by the DLL when nothing asks for it anymore.
local HELD, WISH = {}, {}
local function want(id) if id > 0 then WISH[id] = true end end
local function drop(id) return env0(9516, id) end
local function renew(id) drop(id); give(id) end
-- effects held as long as the relic is worn: 10 x hero + tier. Those at BASE + 65x are states that attacks already present
-- in the animations depend on; they replace the ordinary attack, whose state (INSTEAD) is then removed as the move sets it.
local HOLD = {[11] = 7020000, [13] = BASE + 651, [21] = BASE + 652, [22] = BASE + 653, [23] = BASE + 654, [24] = BASE + 655, [33] = BASE + 656, [41] = BASE + 671, [44] = BASE + 657,
              [52] = BASE + 671, [53] = BASE + 658, [54] = BASE + 659, [62] = BASE + 660, [93] = BASE + 662, [103] = BASE + 663}
local INSTEAD = {[22] = 7010001, [33] = 7010601, [54] = 7310002}
local MALUS = {[24] = 8760200, [34] = 6840100, [44] = BASE + 673, [54] = 8761100, [64] = BASE + 674, [94] = 6851200}
local worn = {}
function NF.relic(tier) return worn[tier] end
function NF.burden(h)
  if not on(RELICS) then for k = 1, 4 do worn[k] = false end
  elseif NF.clock >= (NF.weighed or 0) then for k = 1, 4 do worn[k] = h > 0 and has(BASE + 595 + 4 * h + k) end end
  for k = 1, 4 do local i = INSTEAD[10 * h + k]; if worn[k] and i and has(i) then drop(i) end end
  if NF.clock < (NF.weighed or 0) then return end
  NF.weighed = NF.clock + 0.25; WISH = {}
  if NF.mine then for slot = 0, options[SLOTS] - 1 do for j = 0, 4 do want(env0(9517, slot, j)) end end end
  NF.spare = worn[4] and (h == 1 or h == 3)
  NF.rate = worn[4] and (h == 1 or h == 10) and 0.85 or 1                                  -- "Ultimate Art gauge charges slower"
  if h > 0 then
    if on(SAFE) then want(BASE + 650) end
    if on(ARMOR) and NF.mine then local t = math.max(0, math.min(10, math.floor((env0(9515) - 1) / 12))); if t > 0 then want(BASE + 570 + t) end end
    for k = 1, 4 do if worn[k] then want(HOLD[10 * h + k] or 0); want(MALUS[10 * h + k] or 0) end end
    if h == 6 then
      if worn[1] and NF.spirit then want(7220001); want(7220002) end
      if worn[3] and (NF.spirit or (NF.allies or 0) > 0) then want(BASE + 661) end          -- alone, the Revenant would lose her health for nothing
    elseif h == 8 and worn[4] and has(707060) then want(7034402) end
  end
  for id in pairs(WISH) do HELD[id] = true; keep(id) end
  for id in pairs(HELD) do if not WISH[id] then HELD[id] = nil; drop(id) end end
end
local LAST = {[30030] = true, [30040] = true, [30050] = true, [32030] = true, [32040] = true, [32050] = true, [35030] = true, [35040] = true, [35050] = true}
local boons = {
  {hook = function() if worn[2] then NF.gauge = math.min(100, NF.gauge + 18 * NF.rate) end end},
  {},
  {ult = function() if worn[2] then renew(7034702) end end},
  {ult = function() if worn[1] then NF.coin = NF.time + 12.5 end end,
   kill = function() if worn[1] and NF.time < (NF.coin or 0) then renew(7032704) end end,
   hit = function()                                  -- the last hit of a dagger chain
     if not worn[2] or NF.time - (NF.reprised or -9) < 1 then return end
     local n, cat = env0(9531, 5), env0(9531, 8)
     if (n == 30050 or n == 32050 or n == 35050) and (cat == 20 or cat == 273) then NF.reprised = NF.time; env0(9537, NF.floor or 0, 40) end
   end},
  {struck = function() if worn[1] then keep(7031302) end end, raise = function() env0(9525, 1); NF.stela = NF.time + 45 end,
   kill = function() if worn[2] and NF.time < (NF.stela or 0) and env0(9525, 0) < 1500 then give(7090306) end end},
  {ult = function()
     if worn[3] and (NF.spirit or (NF.allies or 0) > 0) then env0(9519, 50) end
     if worn[4] then give(BASE + 525) end
   end},
  {absorb = function(e) if worn[1] then renew(7500600 + e) end; if worn[2] then give(BASE + 526) end end,
   ult = function() if worn[3] then renew(7034102) end; if worn[4] then env0(9519, 20); renew(7032903) end end},
  {reveal = function() if worn[1] then give(7034502) end end, roar = function() if worn[2] then give(7011701) end end, ability = function() if worn[3] then renew(7500702) end end},
  {study = function(buff) if buff == 1 then if worn[1] then give(BASE + 527) end; if worn[4] then renew(7500801) end end end},
  {ult = function() if worn[2] then renew(7036801) end; if worn[4] then drop(BASE + 110); NF.full_at = NF.time end end,
   hit = function() if worn[1] and LAST[env0(9531, 5)] then renew(7036901) end end}}
function NF.boon(what, ...) local f = NF.mine and boons[NF.hero] and boons[NF.hero][what]; if f then f(...) end end
local function deeds()                                -- enemy killed; enemy analyzed for the first time
  if has(BASE + 361) then if not NF.slain then NF.slain = true; NF.boon("kill") end else NF.slain = nil end
  if NF.hero == 9 and worn[2] and NF.clock > (NF.counted or 0) then NF.counted = NF.clock + 0.5; for _ = 1, env0(9518) do give(BASE + 672) end end
end

---- 5. at every frame -------------------------------------------------------------------------------------------------
local each = {
  function(dt)                                       -- Wylder: claw shot and sixth sense
    if not NF.saved and (NF.mine or not dll) then    -- never for an ally's hero: this computer would heal its own copy of someone on the ground
      if env0(1000) > 1 then NF.fatal = nil; undying()
      else                                           -- the dodge starts from ExecDamage; grabs, falls and poison do not go through it
        NF.fatal = NF.fatal or NF.time; if not dll or NF.time - NF.fatal > 0.2 then NF.saved = true; NF.spared_at = NF.time; give(BASE + 331) else undying() end
      end
    end
    if GetVariable("AddFookShotBlend") == 1 then N.ExecFookShot() end
    if GetVariable("TimeActEditor_07") == 1 then SetVariable("AddFookShotBlendSelector", 1) end
    local fire = IsNodeActive("FookShotFire_CMSG00") == TRUE or IsNodeActive("AirFookShotFire_CMSG") == TRUE
    -- the throw does not go through `all`: a blow taken or blocked before it would leave the wrist bent for the attack that follows
    if fire then loosen() else
      for _, k in ipairs({"FookShotMove_CMSG", "FookShotMoveBreak_CMSG", "FookShotPull_CMSG", "AirFookShotMove_CMSG", "AirFookShotMove_Land_CMSG", "AirFookShotPull_CMSG"}) do
        if IsNodeActive(k) == TRUE then loosen(); break end
      end
    end
    if not fire then NF.thrown = nil elseif not NF.thrown then NF.thrown = NF.time; NF.thrown_at = NF.time end
    local since = fire and NF.time - NF.thrown or 0  -- the chain unfolds from 0.17 to 0.47 s
    if since > 0.17 and since < 0.65 and NF.hook == 0 then
      -- the targeted enemy comes before the scenery behind it; 20 and 21 come from the DLL, according to its size
      local prey = NF.mine and env0(9534, math.floor(since * 1000), NF.hit and 1 or 0) or 0
      if prey == 1 then give(BASE + 310) end         -- the scenery: the other computers learn it from this effect
      NF.hook = prey > 0 and prey or NF.hit and 21 or not (dll and NF.mine) and has(BASE + 310) and 1 or 0
    end
    -- the enemy the chain would reach, for Nightreign's reticle: while aiming, and until the chain leaves
    NF.aimed = dll and NF.mine and (GetVariable("AddFookShotBlend") == 1 or fire and since < 0.17) and env0(9559) or 0
    -- only once per throw
    if NF.thrown and (NF.hook or 0) ~= 0 and NF.thrown - (NF.caught or -9) > 1 then NF.caught = NF.thrown; NF.boon("hook") end
    if dll and NF.hook == 20 and NF.mine then
      local n = env0(9531, 5); if n == 500010 or n == 505010 then NF.landed = env0(9538, env0(9531, 6), dt * 10000) == 1 or NF.landed
      elseif n == 500015 or n == 505015 then env0(9538, env0(9531, 6), 0) end
    elseif dll and NF.hook == 1 and NF.mine then
      local n = env0(9531, 5); if n == 500010 or n == 505010 then NF.landed = env0(9560, env0(9531, 6), dt * 10000) == 1 or NF.landed end
    end
  end,
  function(dt)                                       -- Guardian: wings
    -- the dive leaves 30 points; the protection takes 5 per second, and letting go of the key keeps the rest
    if IsNodeActive("DragoonJumpLand_CMSG") == TRUE or IsNodeActive("DragoonJumpLandLoop_CMSG") == TRUE then
      NF.wings = math.max(0, (NF.wings or (NF.mine and NF.gauge or 30)) - 5 * dt); if NF.mine then NF.gauge = NF.wings end
    else NF.wings = nil end
  end,
  nil,
  function()                                         -- Duchess: Restage deals half the damage of the last three seconds again
    N.ExecChangeDejavuBlend()
    if N.ExecDejavu() == TRUE then
      spend(SKILL); local n = 0
      if NF.mine then env0(9537, NF.floor or 0, NF.relic(3) and 60 or 0)
      else for _, t in ipairs(NF.hits) do if NF.time - t < 3 then n = n + 1 end end end
      give(BASE + 320 + n); NF.hits = {}
    end
  end,
  function(dt)                                       -- Raider: during Retaliate, a killing blow leaves a little health
    if has(103020) then undying() end
    if dll and NF.mine then local n = env0(9531, 5); if n >= 541000 and n < 543000 then NF.hold(dt) end end
  end,
  function(dt)                                       -- Revenant: the chosen spirit arrives in the middle of the move
    if on(SPIRITS) then heal(dt); NF.family()
    else
      for k = 0, 2 do
        local good = IsNodeActive("NecromanceSummon" .. (k + 1) .. "_CMSG00") == TRUE
        if good or IsNodeActive("NecromanceSummon" .. (k + 1) .. "_Fail_CMSG00") == TRUE then
          -- without the DLL, Elden Ring only accepts one spirit per rest: the next calls raise specters
          if NF.calling ~= k then NF.calling = k; NF.call_at = NF.time end
          if NF.call_at and NF.time - NF.call_at > 0.57 then
            NF.call_at = nil
            if good then NF.called = true; NF.spirit = k; give(270000 + 1000 * k) else NF.last_call = NF.time; give(BASE + 524) end
          end
          return
        end
      end
      NF.calling = nil
      if NF.spirit and IsNodeActive("NecromanceSummonReturn_CMSG00") == TRUE then give(270000 + 1000 * NF.spirit); NF.spirit = nil end
    end
    if env0(9550, 35) ~= 1 and (NF.mine or not dll) and has(BASE + 361) then  -- Necromancy: a wounded enemy sometimes rises when it dies (native/src/risen.rs); without the DLL, a specter replaces it
      if not NF.killed then NF.killed = true; if math.random(100) <= 35 then give(BASE + 524) end end
    else NF.killed = nil end
  end,
  function()                                         -- Recluse: absorbed elements; her cocktails and Soulblood Song follow her level or her staff
    residues(); if NF.mine and NF.clock > (NF.brewed or 0) then NF.brewed = NF.clock + 0.5; env0(9555, env0(9515)) end
  end,
  function(dt)
    if has(707060) then N.BanSprint() end
    -- where the cursed sword is: at the hip (1), in the right hand (4), on the point of the parry pose as long as the guard says so (2, effect 707065), or on
    -- its way back to the sheath (3), which already counts as holding the katana with one hand. 0: one hand, no stance
    if NF.mine then
      if IsNodeActive("DemonSwordStanceEnd_CMSG00") == TRUE then NF.sheath = NF.sheath or NF.time else NF.sheath = nil end
      local at = NF.sheath and NF.time - NF.sheath
      local place = at and (at >= 0.53 and 1 or at >= 0.13 and 3 or 4) or c_Style ~= HAND_RIGHT_BOTH and 0 or not has(707060) and 1 or has(707065) and 2 or 4
      if place ~= NF.place then NF.place = place; env0(9556, place) end
    end
    tenacity(); edge()
    NF.beast_watch()
  end,
  function()                                         -- Scholar: analyzing for long brings more (native/src/powers.rs)
    if IsNodeActive("PhotoShootAct_Upper Selector") == TRUE then
      if not NF.studied then NF.studied = true; cool(); if not dll then give(BASE + 520 + GetVariable("IsBuffMode")) end; NF.boon("study", GetVariable("IsBuffMode")) end
    else NF.studied = nil end
  end,
  trance}
NF.each = each
-- Aspects of the Crucible: the beast. Nightreign hides the player and gives them the controls of a creature (script c9997.hks); here the player
-- takes its body, and these controls are reproduced: R1 chains four hits, R2 hits hard, L1 roars, L2 throws the final blow.
local BEAST = BASE + 370
local function play(n) if n == 20000 or n == 3030 then NF.boon("roar") end; if n ~= 20010 and n ~= 3035 then NF.leaving = nil end; NF.pose, NF.pose_at = n, NF.time; act0(154, HAND_RIGHT); ExecEventAllBody("W_NfBeast" .. n) end
-- The hero's body comes back in the beast's posture, and takes a third of a second to stand up, all limbs twisted: nobody sees them until then
local function beast_over() NF.beast, NF.leaving = nil, nil; NF.veil = NF.time; give(BASE + 204); ExecEventAllBody("W_Idle") end
function NF.unveil()
  if not NF.veil or not dll then return end
  local since = NF.time - NF.veil; env0(9562, since < 0.3 and 1000 or 20); if since >= 0.3 then NF.veil = nil end
end
local FOLLOW = {[0] = {3000, 3005}, [2000] = {3000, 3005}, [2100] = {3000, 3005}, [3000] = {3001, 3005}, [3001] = {3002, 3005}, [3002] = {3003, 3005}, [3003] = {3000, 3005},
                [3005] = {3001, 3007}, [3007] = {3000, 3005}, [3010] = {3001, 3007}, [3015] = {3001, 3005}, [3016] = {3001, 3005}, [3017] = {3001, 3005}, [6000] = {3010, 3005}}
local JUMP, AIR = {[6110] = true, [6120] = true, [6130] = true}, {[6110] = true, [6120] = true, [6130] = true, [7000] = true}
-- The keys of the skill and of the ultimate art, read by the DLL: the game's quick access swallows them (action key held), and it knows nothing of the
-- keyboard's. Kept from the moment a blow takes the next one (0.65 s, 0.17 s for a roll, as in Nightreign) until it may start
local function beast_wish(n)
  local since = NF.time - (NF.pose_at or NF.time)
  local calm = n == 0 or n >= 2000 and n < 3000
  if n ~= 20000 and not AIR[n] and (calm or since > (n == 6000 and 0.17 or 0.65)) then
    for _, a in ipairs({SKILL, ULTRA}) do if direct(9541, a) > 0 then NF.wish, NF.wished = a, NF.time; direct(9541, a, 1) end end
  end
  if NF.wish and NF.time - NF.wished > 1.5 then NF.wish = nil end
  return NF.wish and (calm or env0(2000) == TRUE or env0(339, 0) == TRUE) and NF.wish or nil
end
local function beast_attack(n)
  local r1, r2 = env0(1106, ACTION_ARM_R1) == TRUE, env0(1106, ACTION_ARM_R2) == TRUE
  local l1, l2 = env0(1106, ACTION_ARM_L1) == TRUE, env0(1106, ACTION_ARM_L2) == TRUE
  local wish = beast_wish(n)
  if not (r1 or r2 or l1 or l2 or wish) then return false end
  if env0(1001) <= 0 then NF.wish = nil; ResetRequest(); return false end
  local next = FOLLOW[n] or FOLLOW[0]; SetAIActionState()
  if AIR[n] then if r1 or r2 then play(3015); return true end return false end
  NF.wish = nil
  if r1 then play(next[1])
  elseif wish == ULTRA then play(20010)
  elseif r2 then play((0 < env0(1108, ACTION_ARM_ACTION) or direct(9541, ULTRA, 2) > 0) and 20010 or next[2])       -- the ultimate art, again: end of the form
  elseif l1 then play(3030)
  else play(3035) end
  return true
end
local function beast_move()
  local v = GetVariable("MoveSpeedLevel")
  if v <= 0 then return false end
  play(v < 0.75 and 2000 or 2100); return true
end
local function beast_update(n)
  NF.beast_seen = NF.time; SetThrowAtkInvalid()          -- no critical hit: Nightreign's creature has none (nothing for it in ThrowParam)
  local over = (NF.beast or 0) <= NF.time
  local since = NF.time - (NF.pose_at or NF.time)
  local still = n == 0 or n == 2010 or n == 2110
  if still then act0(9100) end                       -- only at rest: during an attack, it would cancel its hits
  if n < 3000 or n >= 6000 then act0(2018) end      -- it runs wherever it wants, but strikes towards the locked enemy
  if n == 20010 or n == 3035 then                    -- the body fades, then the hero comes back; what is left of the gauge is kept
    NF.leaving = true
    if since > (n == 3035 and 3.67 or 0.57) or env0(339, 0) == TRUE then beast_over() end
    return
  end
  if env0(202) == DAMAGE_TYPE_DEATH_FALLING then beast_over(); ExecEventAllBody("W_FallDeath"); return end
  if n == 7000 or n == 3015 or n == 3016 then
    act0(147)
    if (n ~= 3015 or since > 0.4) and (env0(201) == TRUE or n ~= 7000 and env0(200) == FALSE) then play(n == 7000 and 7400 or 3017); return end
    if n == 3015 and env0(339, 0) == TRUE then play(3016); return end
    if n == 7000 and not over and beast_attack(n) then return end
    if since > 8 then beast_over(); ExecEventAllBody("W_FallDeath") end
    return
  end
  if env0(200) == TRUE and not (JUMP[n] and since < 0.5) then play(7000); return end
  if n == 3000 or n == 3010 then act0(2001, n == 3000 and 1.2 or 0.85) end
  -- time is up: the blow under way lands (effect 707120, as in Nightreign), then the form ends. Nothing else may start: one more blow would bring
  -- the effect back, and striking without a pause kept the form forever
  if over and n ~= 20000 then
    if not has(707120) or env0(339, 0) == TRUE then play(20010) else act0(2027) end
    return
  end
  if n == 2100 and GetVariable("MoveSpeedLevel") > 1.1 then act0(2001, 1.3) end      -- sprint: Nightreign's beast only walks and runs, the button would do nothing
  if n == 0 or n == 2000 or n == 2100 then SetTurnSpeed(360) else act0(2027) end
  if beast_attack(n) then return end
  if not JUMP[n] and env0(1106, ACTION_ARM_CHANGE_STYLE) == TRUE then
    local v = GetVariable("MoveSpeedLevel"); SetAIActionState(); play(v >= 0.75 and 6130 or v > 0 and 6120 or 6110); return
  end
  if env0(1106, ACTION_ARM_ROLLING) == TRUE then NF.wish = nil; SetAIActionState(); play(6000); return end
  if n == 0 then beast_move()
  elseif n == 2000 or n == 2100 then
    local v = GetVariable("MoveSpeedLevel")
    if v <= 0 then play(n + 10) elseif (v < 0.75) ~= (n == 2000) then beast_move() end
  else
    if env0(2000) == TRUE and beast_move() then return end
    if env0(339, 0) == TRUE then play(0) end
  end
end
for _, n in ipairs({0, 2000, 2010, 2100, 2110, 3000, 3001, 3002, 3003, 3005, 3007, 3010, 3015, 3016, 3017, 3030, 3035, 6000, 6110, 6120, 6130, 7000, 7400, 20000, 20010}) do
  ER["NfBeast" .. n .. "_onUpdate"] = function() beast_update(n) end
end
function DemonBeastIdle_onUpdate() ExecEventAllBody("W_Idle") end
local WILD = 15                                       -- seconds in this form; the gauge drains over that time, and leaving early keeps the rest
function NF.beast_watch()
  NF.unveil()
  if NF.beast_at then
    if IsNodeActive("DemonBeastStart_CMSG") ~= TRUE and NF.time - NF.beast_at > 0.3 then NF.beast_at = nil             -- interrupted
    elseif NF.time - NF.beast_at > 0.65 then                                   -- the beast appears in the middle of the roar
      NF.beast_at, NF.leaving = nil, nil; NF.beast = NF.time + WILD; NF.beast_seen = NF.time; give(BEAST); give(BASE + 371); play(20000)
    end
  elseif NF.beast then
    SetThrowAtkInvalid()
    if NF.leaving then NF.beast = NF.beast + (NF.dt or 0) end
    NF.gauge = 100 * math.max(0, math.min(1, (NF.beast - NF.time) / WILD))
    if env0(1000) <= 1 or not has(BEAST) and NF.pose ~= 20000 then beast_over()      -- no health left: the hero takes their form back
    elseif NF.time - NF.beast_seen > 0.3 and (IsNodeActive("Idle_CMSG") == TRUE or GetVariable("LocomotionState") == 1) then play(0) end
  elseif has(BEAST) then give(BASE + 204) end
end
-- Scholar: a thrust with his rapier (animations a279) turns into a step back when dodging is pressed, as long as the thrust allows it (effect 708200)
for side, list in pairs({Right = {"Light1", "Light2", "Light3", "Light4", "Light5", "Backstep"}, Both = {"Light1", "Light2", "Light3", "Light4", "Light5", "Backstep"},
                         Left = {"Heavy1", "Heavy2", "Heavy3", "Heavy4", "Heavy5"}}) do
  for _, n in ipairs(list) do
    local k = "Attack" .. side .. n .. "_onUpdate"; local attack = ER[k]
    ER[k] = function(...)
      if NF.hero == 9 and NF.mine and env0(1108, ACTION_ARM_SP_MOVE) > 0 and has(708200) and env0(9531, 8) == 279 then
        ExecEventAllBody("W_Attack" .. side .. "BackStepCancel"); return
      end
      return attack(...)
    end
  end
end
-- Standing posture of each hero: the animations say how much of it shows (TimeActEditor_13 to 15: body, left leg, right leg; moveset.py). The
-- moves of Elden Ring's other weapons say nothing: the posture then fades instead of vanishing in one image
local LIMBS = {PoseAnime_Addtive_UpperBody = "TimeActEditor_13", PoseAnime_Addtive_LeftLeg = "TimeActEditor_14", PoseAnime_Addtive_RightLeg = "TimeActEditor_15"}
NF.limbs = {}
-- An item, a weapon put away or taken out: only the upper body plays that move, but it asks for the whole standing posture. The legs that walk
-- under it keep the tenth of it that walking has
local WALK, walking = 0.1, Move_onUpdate
function Move_onUpdate(...) NF.legs = 2; return walking(...) end
-- Hanging from a ledge: Nightreign's moves ask for the whole standing posture there too, and the hero stood with both feet flat on nothing. Their legs are
-- left to the move; pulling oneself up then brings the posture back by itself, once the feet are on the stone
for _, k in ipairs({"Climb_Middle_Start_onUpdate", "Climb_High_Start_onUpdate"}) do
  local old = rawget(ER, k); ER[k] = function(...) NF.hangs = 2; return old(...) end
end
function NF.posture(h, dt)
  local walks, hangs = (NF.legs or 0) > 0, (NF.hangs or 0) > 0; if walks then NF.legs = NF.legs - 1 end; if hangs then NF.hangs = NF.hangs - 1 end
  for k, source in pairs(LIMBS) do
    local goal, now = h > 0 and GetVariable(source) or 0, NF.limbs[k] or 0
    if (walks or hangs) and k ~= "PoseAnime_Addtive_UpperBody" then goal = hangs and 0 or math.min(goal, WALK) end
    now = now < goal and math.min(goal, now + dt * 6) or math.max(goal, now - dt * 6)
    NF.limbs[k] = now; SetVariable(k, now)
  end
end
local feet = Master_Layer_onGenerate
function Master_Layer_onGenerate(...)
  -- standing only: walking and running keep a tenth of the posture, and Elden Ring's own feet, which hardly moved otherwise
  if NF.hero > 0 and (NF.limbs.PoseAnime_Addtive_LeftLeg or 0) + (NF.limbs.PoseAnime_Addtive_RightLeg or 0) > 1 then return stance(...) end
  return feet(...)
end
-- his Single Shot does not empty the quiver
for _, k in ipairs({"LongBowSnipeStart_onUpdate", "LongBowSnipeCancelEarly_onUpdate"}) do
  local old = ER[k]
  ER[k] = function(...) NF.drawn = NF.time; return old(...) end
end
-- the Raider's stela carries on top the one who raises it, and the allies who stood there (it gives them effect 704100)
local raising = RockWallAttackStart_onUpdate
function RockWallAttackStart_onUpdate(...)
  if dll and NF.mine and NF.time - (NF.raised or -9) > 1 then NF.boon("raise") end
  if dll then NF.raised = NF.time; if env0(9524, 0) == 1 then NF.lofty = NF.time + 0.2 end end
  return raising(...)
end
local falling = ExecFallStart
function ExecFallStart(...)                            -- leaving the ground with the stela is not a fall
  if NF.lofty and NF.time < NF.lofty then return FALSE end
  if NF.hero == 2 and IsNodeActive("DragoonJumpStart_CMSG") == TRUE then return FALSE end          -- nor is the Guardian's dive: it ends with its blow
  if NF.hero == 1 and env0(200) == TRUE then           -- nor is leaving it at the end of the claw shot: the hero leaps on
    local ground = IsNodeActive("FookShotMove_CMSG") == TRUE or IsNodeActive("AirFookShotMove_Land_CMSG") == TRUE
    if ground or IsNodeActive("AirFookShotMove_CMSG") == TRUE then
      if (NF.hook == 20 or NF.hook == 1 and dll and NF.mine) and not NF.landed and NF.thrown_at and NF.time - NF.thrown_at < 1.8 then return FALSE end      -- still being pulled to the enemy
      SetVariable("JumpAttackForm", 0); SetVariable("JumpUseMotion_Bool", false); SetVariable("JumpMotion_Override", 0.01)
      SetVariable("JumpAttack_Land", 0); SetVariable("SwingPose", 0); IS_ATTACKED_JUMPMAGIC = FALSE
      SetVariable("JumpDirection", 0); SetVariable("JumpAngle", 0); SetVariable("JumpFookShotVariation", ground and 1 or 2)
      SetVariable("JumpAttack_HandCondition", c_Style == HAND_RIGHT and 0 or c_Style == HAND_LEFT_BOTH and GetEquipType(HAND_LEFT, WEAPON_CATEGORY_CROSSBOW) == TRUE and 3 or 1)          -- the grip of now, not of the last jump
      ExecEventAllBody("W_Jump_FookShot"); return TRUE
    end
  end
  NF.vault = nil
  return falling(...)
end
local function hoisted()
  if env0(9524, 2) == 1 then NF.lofty = NF.time + 0.2 end                 -- going up with an ally's
  local blessed = has(704100)
  if blessed and not NF.blessed then NF.lifted = NF.time end
  NF.blessed = blessed
  if NF.lifted and NF.time - (NF.raised or -9) > 0.3 and (NF.time - NF.lifted > 0.8 or env0(9524, 1) == 1) then NF.lifted = nil end
end
-- resting gives Sixth Sense back
function NF.rested(long)
  NF.saved, NF.called, NF.falls = nil, nil, nil; NF.fell = {}; NF.life = {[0] = 1000, 1000, 1000}
  if NF.spirit then if long then NF.want = nil; dismiss() else env0(9506, 1000) end end
end
-- sitting at a site of grace: not all these moves have a function in the game script
local REPOSE = {[67000] = true, [67010] = true, [67011] = true, [68010] = true, [68011] = true, [68110] = true, [68111] = true}
function NF.sitting()
  if REPOSE[env0(9531, 5)] then if not NF.seated then NF.rested(true) end; NF.seated = NF.clock
  elseif NF.seated and NF.clock - NF.seated > 0.5 then NF.seated = nil end
end
-- Spells carried by the staff or seal (native/src/spells.rs), as in Nightreign: the light attack of the hand holding it casts the first,
-- the heavy one the second. Memorized spells stay: they come before the catalyst's in the list, and the light attack casts the chosen one.
do
  local HEAVY, ASKS = {[ACTION_ARM_MAGIC_R] = ACTION_ARM_R2, [ACTION_ARM_MAGIC_L] = ACTION_ARM_L2}, {[1106] = true, [1108] = true, [1122] = true}
  local engine = env
  function env(id, a, ...)      -- Elden Ring's script only casts a spell with the light attack: for the second one, the heavy attack stands in for it
    if NF.second and a == NF.second and ASKS[id] then return env0(id, HEAVY[a]) end
    if a == nil then return engine(id) end
    return engine(id, a, ...)
  end
  for _, k in ipairs({"ExecMagic", "ExecJumpMagic", "ExecFallMagic"}) do
    local cast = ER[k]
    ER[k] = function(...)
      if not NF.casts or c_HasActionRequest == FALSE then return cast(...) end
      local before = NF.second; NF.second = nil
      local hand, heavy
      for _, a in ipairs({ACTION_ARM_MAGIC_R, ACTION_ARM_MAGIC_L}) do
        local h = a == ACTION_ARM_MAGIC_L and (c_Style == HAND_RIGHT and 0 or nil) or a == ACTION_ARM_MAGIC_R and (c_Style == HAND_LEFT_BOTH and 0 or 1) or nil
        if h and not hand then
          if env0(1106, a) == TRUE then hand = h
          elseif env0(1106, HEAVY[a]) == TRUE and env0(1108, ACTION_ARM_ACTION) <= 0 then hand, heavy = h, a end
        end
      end
      if not hand then NF.second = before; return cast(...) end
      if env0(9545, hand, heavy and 1 or 0, NF.hero) ~= 1 then return cast(...) end
      NF.second = heavy
      local r = cast(...)
      if r ~= TRUE then NF.second = nil end
      return r
    end
  end
  function NF.let_go() if NF.second and env0(1108, HEAVY[NF.second]) <= 0 then NF.second = nil end end
end
function NF.spells(h)
  NF.let_go()
  local seated = NF.seated ~= nil; NF.casts = h > 0 and on(SPELLS) and not seated
  if NF.clock > (NF.lent or 0) or seated ~= NF.lent_seated then NF.lent, NF.lent_seated = NF.clock + 0.25, seated; env0(9544, NF.casts and h or 0) end
end
-- Nightreign's display, drawn by the DLL (native/src/hud.rs): one value per number
local function drawn() return dll and on(GAUGE) end
for _, k in ipairs({"ModeStart", "ModeLoop", "Summon1", "Summon2", "Summon3", "SummonReturn"}) do      -- lyre in hand: the names show
  local n = "Necromance" .. k .. "_Upper_onUpdate"; local old = rawget(ER, n)
  if old then ER[n] = function(...) NF.lyre = NF.time; return old(...) end end
end
function NF.hud(h)
  local function put(k, v) env0(9530, k, math.floor(v)) end
  local skill = 1000
  if NF.trance and not NF.better then skill = 1000 * NF.trance / 8
  elseif NF.trance and not NF.spare then skill = 0
  elseif not NF.skill_ready() then skill = math.max(0, math.min(999, 1000 * (1 - ((NF.full_at or NF.time) - NF.time - (NF.spare and COOLDOWN[h] or 0)) / COOLDOWN[h]))) end
  put(1, skill); put(2, NF.ult_ready() and 1000 or math.min(999, NF.gauge * 10)); put(15, NF.free() and 1 or 0)
  if h == 7 then
    for k = 1, 3 do put(3 + k, NF.elements[k] or 0) end
    put(18, GetVariable("IsLockon") == true and env0(9508, 0) or 0)                     -- the circle surrounds the lock-on point: nothing without it
    put(7, #NF.elements == 3 and MIX[key(NF.elements)] + 1 or 0)
  elseif h == 6 then
    local ready = 0; for k = 0, 2 do put(9 + k, NF.life[k]); if not NF.fell[k] then ready = ready + 2 ^ k end end
    put(16, ready); put(8, NF.spirit and 1 or 0); put(12, NF.time - (NF.lyre or -9) < 0.15 and 1 or 0)
  end
  if h == 1 then put(19, NF.aimed or 0) end
  put(13, NF.down and math.ceil(NF.need) or 0); put(17, NF.falls or 0); put(14, NF.endless and 2000 or 1000 * (NF.left or 0) / 15)
  put(0, h)                     -- last: the rest is up to date
end
local update = Update
function Update()
  NF.steady()
  update()
  local h = 0
  for i = 1, 10 do if has(BASE + i) then h = i; break end end
  NF.hero = h
  if dll then     -- endless arrows: from the shot's request to its release (the arrow is counted a few frames later), never while picking an item up
    if env0(1108, ACTION_ARM_R1) > 0 or env0(1108, ACTION_ARM_R2) > 0 then NF.drawn = NF.time end
    if env0(1106, ACTION_ARM_USE_ITEM) == TRUE then NF.drawn = nil end
    local shooting = NF.drawn and NF.time - NF.drawn < 1.5 or NF.shot and NF.time - NF.shot < 1.5
    -- Bagcraft: the item the Scholar just used gains experience
    if env0(1106, ACTION_ARM_USE_ITEM) == TRUE then NF.used = NF.time end
    env0(9528, h == 9 and (NF.used and NF.time - NF.used < 3 and 2 or 1) or 0)
    env0(9507, h == 3 and on(ARROWS) and (shooting and 2 or 1) or 0)
  end
  if NF.shown and NF.shown ~= h then for k = 202, 206 do give(BASE + k) end end       -- another outfit: its icons fade
  if not dll or NF.shown ~= (h > 0 and h or nil) then choose() end
  NF.shown = h > 0 and h or nil
  -- Each computer counts the shared wounds (Communion) and those Ironeye's mark records by itself: the effects set on
  -- an enemy are known to the whole session, not what the DLL deduces from them. Also true for a player of an Elden Ring class.
  NF.clock = (NF.clock or 0) + math.min(GetDeltaTime(), 0.25); NF.mine = dll and env0(9529) == 1
  if NF.mine then
    local floor = env0(9531, 7) > 0 and 1 or 0; NF.floor = floor; NF.allies = env0(9531, 0)
    env0(9535, floor); NF.gauge = NF.gauge + env0(9546) / 100 * (NF.rate or 1)           -- the gauge charges with blows and kills
    if NF.clock > (NF.shared or 0) + 0.1 then NF.shared = NF.clock; env0(9509, floor) end
    env0(9526, floor)
  end
  if dll then NF.burden(h) end
  if NF.mine then NF.sitting(); NF.spells(h) end
  -- quick rest: the DLL heals and refills the flasks near a discovered site of grace, with no enemy around; sitting down remains the long rest
  if NF.mine and on(REST) and NF.clock > (NF.sought or 0) then NF.sought = NF.clock + 0.25; if env0(9543) == 1 then NF.rested(); give(BASE + 675) end end
  NF.posture(h, math.min(GetDeltaTime(), 0.25))
  if h == 0 then return end
  -- running fast is Elden Ring's own move, which costs stamina in any fight: effect 345 takes it for a peaceful run, 346 gives a quarter of the usual recovery
  NF.night = dll and NF.mine and env0(9554) == 1
  if NF.night then give(BASE + 347) elseif NF.mine and has(100002) then give(BASE + 345); if not has(BASE + 346) then give(BASE + 346) end end
  SetVariable("IndexHero", h); SetVariable("UniqueIdleBlend_Upperbody_ChangeIndex", 1)
  local dt = math.min(GetDeltaTime(), 0.25); NF.time = NF.time + dt; NF.dt = dt
  NF.life3, NF.life2, NF.life1 = NF.life2, NF.life1, env0(1000)
  if env0(1000) > 0 then
    local hit = has(BASE + 301)
    if hit and not NF.hit then landed() end
    NF.hit = hit
    -- three points out of 1000 per second, in combat only, as in Nightreign: one, tripled by the effect every outfit carries (602990)
    local fighting; if NF.mine then fighting = env0(9531, 10) > 0 else fighting = NF.hits[1] and NF.time - NF.hits[1] < 10 end
    if fighting and not (NF.better and NF.trance) then NF.gauge = NF.gauge + dt * 0.3 * (NF.rate or 1) end
    NF.gauge = math.min(100, NF.gauge)
  end
  if ISENABLE_WALLJUMP ~= TRUE and env0(201) == TRUE then ISENABLE_WALLJUMP = TRUE end
  if NF.mine then
    if NF.kept ~= h then NF.kept = h; local g = env0(9532, h, -1); if g > NF.gauge * 10 then NF.gauge = g / 10 end; env0(9536, 9) end      -- gauge before the rest or travel
    charge(); unpaid(); deeds(); env0(9532, h, math.floor(NF.gauge * 10))
    local march = gifts(); if not fated() and on(RESCUE) then rescue(dt, march) end
    local n = env0(9531, 5)
    env0(9536, (n >= 202400 and n < 202500 or NF.down) and 0 or env0(201) == TRUE and 1 or env0(200) == TRUE and 2 or 0)
    pacing()
  elseif dll then NF.down = lying(); follow()
  else pacing() end
  if dll then hoisted() end
  soaring()
  if not on(FALL) or NF.time - (NF.soared or -9) < 1 then NF.pit = dll and env0(9523) == 2; if not NF.pit then soft() end end
  -- icons under the health bars: skill (greyed while recharging) and ultimate art ready
  if not drawn() then
    if NF.skill_ready() then keep(BASE + 110 + h) end
    if NF.ult_ready() then keep(BASE + 210 + h) elseif has(BASE + 210 + h) then give(BASE + 203) end
  end
  if each[h] then each[h](dt) end
  if drawn() then NF.hud(h) end
end

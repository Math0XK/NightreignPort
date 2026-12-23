-- Nightfarer Port : competences, techniques ultimes et passifs de Nightreign dans le script du joueur d'Elden Ring.
-- Assemble par skills.py a la suite du script d'origine : NR_DEFINE et NR_SCRIPT y contiennent les scripts de Nightreign.
local ER = _G
local N = {}                    -- environnement des fonctions de Nightreign
NF = {N = N, hero = 0, gauge = 0, time = 0, hits = {}, elements = {}, power = 0, parries = 0}
local NF = NF
local function env0(...) return env(...) end
local act0 = act

---- 1. le script de Nightreign, dans son propre environnement -------------------------------------------------------
N._G = N
N.setmetatable = function(t) return t end
setmetatable(N, {__index = ER})
for _, code in ipairs({NR_DEFINE, NR_SCRIPT}) do
  local f = loadstring(code, "nightreign"); setfenv(f, N); f()
end
NR_DEFINE, NR_SCRIPT = nil, nil
-- ce que les deux jeux definissent vient d'Elden Ring ; seul ce qui n'existe que dans Nightreign est garde
N._G, N.setmetatable, N.global = nil, nil, nil
local extra, common = {}, {}
for k, v in pairs(N) do         -- (retirer une cle pendant le parcours peut le faire tourner sans fin)
  if rawget(ER, k) ~= nil then common[#common + 1] = k
  elseif type(v) == "function" and (string.find(k, "_onUpdate$") or string.find(k, "_onActivate$") or string.find(k, "_onDeactivate$")) then extra[k] = v end
end
for _, k in ipairs(common) do N[k] = nil end
-- le jeu anime l'arme de la main qui attaque : les objets des competences sont sur celle de droite (grappin : gauche dans Nightreign)
function N.SetAttackHand() SetAttackHand(HAND_RIGHT) end
for k, v in pairs(extra) do ER[k] = v end          -- le moteur cherche ces fonctions par leur nom
-- lire une variable que le graphe d'Elden Ring n'a pas interrompt la fonction sans rien dire : elle vaut alors 0
local read, absent = GetVariable, {}
function N.GetVariable(k)
  if absent[k] then return 0 end
  local ok, v = pcall(read, k); if ok then return v end
  absent[k] = true; return 0
end
for _, k in ipairs({"ExecGroundNonCombatAreaEnter", "ExecGroundNonCombatAreaLeave"}) do N[k] = function() return FALSE end end   -- zones de Nightreign

---- 2. ce que le moteur de Nightreign sait dire et pas celui d'Elden Ring -------------------------------------------
local SKILL, ULTRA = 1001, 1002
local BASE = 9700000            -- effets de statut du mod : +n personnage, +100+n recharge, +200 technique prete
local COOLDOWN = {8, 13.5, 10, 12, 12, 0, 0, 0, 12, 14}
N.ACTION_ARM_SKILL, N.ACTION_ARM_ULTRA = SKILL, ULTRA
local button = {[SKILL] = ACTION_ARM_L2, [ULTRA] = ACTION_ARM_R2}
local latch = {}
local function has(id) return env0(1116, id) == TRUE end
local function bool(x) return x and TRUE or FALSE end
local function give(id) act0(2002, id) end
local function keep(id)        -- effet bref, redonne des qu'il s'eteint : le redonner avant ne le prolonge pas
  if not has(id) then give(id) end
end
NF.has = has
local function held(a)          -- duree d'appui ; la touche d'action n'a plus a etre tenue une fois la competence partie
  local t = env0(1108, button[a])
  if t <= 0 then latch[a] = nil; return 0 end
  return (latch[a] or 0 < env0(1108, ACTION_ARM_ACTION)) and t or 0
end
local function asked(a) return env0(1106, button[a]) == TRUE and 0 < env0(1108, ACTION_ARM_ACTION) end
function NF.skill_ready() return NF.hero > 0 and not has(BASE + 100 + NF.hero) end
function NF.ult_ready() return NF.hero > 0 and NF.gauge >= 100 end

local Q = {}
NF.query = Q
Q[369] = function() return bool(NF.skill_ready()) end
Q[370] = function() return bool(NF.ult_ready()) end
Q[371] = function() return NF.hero end
Q[305] = function() return FALSE end               -- reliques
Q[372], Q[373] = Q[305], Q[305]
Q[1011] = function() return 1 end
Q[2012] = Q[305]
Q[411] = Q[305]
Q[412] = function() return NF.hook or 0 end        -- grappin : 0 rien, 1 decor (le heros s'y tire), 21 ennemi (il est tire)
Q[413] = function() return 300 end
Q[375] = function() return math.max(0, (NF.wings or 0) - NF.time) end     -- ailes deployees tant que la touche est tenue
Q[383] = function() return #NF.elements end
Q[389] = function() return 1 end
Q[423], Q[424] = function() return 0 end, function() return 1000 end
Q[425] = Q[305]
Q[380], Q[381], Q[376] = function(k) return bool(NF.called) end, function() return TRUE end, function() return 0 end
Q[1122] = function(a) return button[a] and held(a) or env0(1108, a) end
function N.env(id, ...)
  local q, a = Q[id], ...
  if q then return q(...) end
  if button[a] then
    if id == 1108 then return held(a) elseif id == 1106 then return bool(asked(a)) end
    return FALSE
  end
  return env0(id, ...)
end

---- 3. lancement : action + attaque gauche forte / droite forte, comme dans Nightreign ------------------------------
local all = function(e) SetAttackHand(HAND_RIGHT); ExecEventAllBody(e) end
local half = function(e, b) SetAttackHand(HAND_RIGHT); ExecEventHalfBlend(N[e], b) end
local start = {
  [SKILL] = {
    function() NF.hook = 0; SetVariable("AddFookShotBlend", 1); ResetRequest() end,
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
      NF.parries = 0
      if GetVariable("AddDemonSwordModeBlend") == 0 then SetVariable("AddDemonSwordModeBlend", 1); half("Event_DemonSwordStanceStart", b)
      else half("Event_DemonSwordStanceEnd", b) end
    end,
    function(b) half("Event_PhotoShootStart", b) end,
    false},
  [ULTRA] = {
    function() SetVariable("IndexPileBunker", has(100002) and 2 or has(700510) and 1 or 0); all("W_PileBunkerStart") end,
    function() all("W_DragoonJumpStart") end,
    function() all("W_LongBowSnipeStart") end,
    function() all("W_AllHideStart") end,
    function() all("W_RockWallAttackStart") end,
    function() all("W_LivingDeadStart") end,
    function() all("W_BloodMagicStart") end,
    function() NF.beast_at = NF.time; all("W_DemonBeastStart") end,
    function() all("W_JointChainStart") end,
    function() SetVariable("IsBonusUlt", bool(has(BASE + 362))); all("W_BlinkStakeStart") end}}
NF.start = start
local function spend(a)
  latch[a] = true; NF.last = NF.time
  if a == ULTRA then
    NF.gauge = 0
    if NF.hero ~= 10 then act0(2002, BASE + 522) end
    if NF.hero == 6 then act0(2002, 705000); act0(2002, BASE + 523) end
  elseif COOLDOWN[NF.hero] > 0 then act0(2002, BASE + 100 + NF.hero) end
end
NF.spend = spend
local summon = N.ExecSummon
function N.ExecSummon()
  if NF.time - (NF.last or -9) < 0.4 or NF.called and NF.time - (NF.last_call or -9) < 6 then return FALSE end
  if env0(1106, ACTION_ARM_L2) == TRUE and not NF.spirit then return FALSE end                                  -- personne a renvoyer
  local r = summon(); if r == TRUE then SetVariable("IsEnableSummonAct", NF.called and 1 or 0) end
  return r
end
local function launch(blend)
  local a = asked(ULTRA) and ULTRA or asked(SKILL) and SKILL
  if not a then return end
  local go = start[a][NF.hero]
  if NF.time - (NF.last or -1) < 0.3 then return FALSE end          -- le meme appui ne relance pas
  if has(102065) or not go or not (a == ULTRA and NF.ult_ready() or a == SKILL and NF.skill_ready()) then return FALSE end
  if env0(1001) <= 0 then ResetRequest(); return FALSE end
  g_ComboReset = FALSE; act0(2006, 0)
  if a == ULTRA and NF.hero == 9 then NF.linked = NF.time + 22 end
  spend(a); go(blend)
  SetAIActionState()
  return TRUE
end
NF.launch = launch
-- arc d'Oeil percant : tirs enchaines (R1) et tir charge (R2) de Nightreign ; tenir L1 garde la visee d'Elden Ring
local DASH, STEP, BACK = {W_AttackRightLightDash = 1}, {W_AttackRightLightStep = 1}, {W_AttackRightBackstep = 1}
local NEXT = {}
for _, k in ipairs({"Light1", "Light2", "Light3", "Light4", "Heavy1Start", "Heavy2Start"}) do
  local e = N["Event_AttackArrowBothFire" .. k]; if e ~= nil then NEXT[e] = e end
end
local function shoot(r1, r2, blend)
  local hand = c_Style == HAND_RIGHT_BOTH and HAND_RIGHT or c_Style == HAND_LEFT_BOTH and HAND_LEFT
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
local attack = ExecAttack
function ExecAttack(r1, r2, l1, l2, b1, b2, is_guard, blend, ...)
  if NF.hero > 0 then
    if GetVariable("AddFookShotBlend") == 1 then return FALSE end
    local r = launch(blend); if r then return r end
    if NF.hero == 3 and is_guard ~= TRUE then r = shoot(r1, r2, blend); if r then return r end end
    if NF.hero == 8 and has(707051) and has(707060) and env0(1106, ACTION_ARM_R2) == TRUE then return NF.sword() end
  end
  return attack(r1, r2, l1, l2, b1, b2, is_guard, blend, ...)
end
-- l'art de l'arme (« Degainage » du katana, par exemple) ecoute la meme touche, et passe avant : la competence a la priorite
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

setmetatable(N, {__index = ER, __newindex = ER})   -- desormais, les variables du script restent communes

---- 4. ce que chaque heros a de particulier ------------------------------------------------------------------------
-- esquives : le selecteur de Nightreign, avec les memes conditions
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
function ExecEvasion(...)
  if NF.hero > 0 then
    SetWeightIndex(); local v = variation(); SetVariable("RollingVariationIndex", v)
    local roll = env0(1106, ACTION_ARM_ROLLING); local r = evasion(...)
    if v == 6 and r == TRUE and roll == TRUE then NF.steel = true end               -- le geste d'ancrage est une esquive faite bouclier leve
    return r
  end
  return evasion(...)
end

-- Forban : en Riposte, les coups recus ne le renversent pas et chargent la version amelioree
local WEIGHT = {[DAMAGE_LEVEL_NONE] = 3, [DAMAGE_LEVEL_MINIMUM] = 3, [DAMAGE_LEVEL_SMALL] = 5, [DAMAGE_LEVEL_MIDDLE] = 15, [DAMAGE_LEVEL_LARGE] = 20, [DAMAGE_LEVEL_PUSH] = 20}
local damage = ExecDamage
function ExecDamage(...)
  if NF.beast then return FALSE end                  -- la bete ne flechit pas
  if NF.hero == 5 and has(103020) then
    local level = env0(236)
    if env0(256) == TRUE or level ~= DAMAGE_LEVEL_NONE then
      NF.power = NF.power + (WEIGHT[level] or 30)
      if NF.power >= 100 and not has(704011) then give(704011) end
      SetVariable("AddDamageSmashAttackStance_Blend", 1); ExecEventNoReset("W_AddDamageSmashAttackStance")
      return FALSE
    end
  end
  return damage(...)
end

-- Executeur : dans la posture de l'epee maudite, la garde devie ; trois parades revelent la lame
local engine = env
function env(id, a, ...)
  if a == nil then return engine(id) end
  if a == 102000 and id == 1116 and NF.hero == 8 and engine(1116, 707060) == TRUE then return TRUE end
  return engine(id, a, ...)
end
local parry = SetJustGuardSucceedEffect
function SetJustGuardSucceedEffect(...)
  if NF.hero == 8 and has(707060) then
    NF.parries = NF.parries + 1; NF.gauge = NF.gauge + 2
    if NF.parries >= 3 then give(707051) end
  end
  return parry(...)
end
function NF.sword()
  SetVariable("IndexDemonSwordArts", 0); NF.parries = 0; g_ComboReset = FALSE; act0(2006, 0); ExecEventAllBody("W_DemonSwordArts"); SetAIActionState(); return TRUE
end
local AILMENTS = {2, 5, 6, 116, 260, 436, 437}      -- poison, putrefaction, saignement, fleau, gelure, sommeil, folie
local function tenacity()
  local sick = false
  for _, k in ipairs(AILMENTS) do if env0(305, k) == TRUE then sick = true end end
  if NF.sick and not sick then give(BASE + 380) end
  NF.sick = sick
end

-- Anachorete : absorbe un element par usage ; au troisieme, l'usage suivant lance le cocktail correspondant
local ABSORB = {706001, 706000, 706002, 706003}         -- magie, feu, foudre, sacre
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
    local e = math.random(1, 4); NF.absorb = false; NF.elements[#NF.elements + 1] = e; give(ABSORB[e])
  end
  if finish then return finish(...) end
end
local function residues()
  for k = 1, 3 do
    local e = NF.elements[k]
    if e then keep(BASE + 390 + 10 * k + e)
    else for j = 1, 4 do if has(BASE + 390 + 10 * k + j) then give(BASE + 203 + k); break end end end
  end
end

-- Fossoyeuse : la transe dure 15 s ; amelioree, elle vit sur la jauge de la technique ultime
local function trance(dt)
  local before = GetVariable("AddTranceBlend"); local was = GetVariable("IndexTranceBlend")
  N.ExecChangeTranceBlend(); N.ExecTrance()
  if before == 0 and GetVariable("AddTranceBlend") == 1 then spend(SKILL) end
  if before == 1 and was == 3 and GetVariable("IndexTranceBlend") == 0 then
    NF.better = GetVariable("IsEnhanceTrance") == 1; NF.trance = 15; NF.chain = 0; give(NF.better and 709010 or 709000)
  end
  if not NF.trance then return end
  local stop = N.ExecTranceEnd() == TRUE
  if NF.better then NF.gauge = NF.gauge - dt * 5; stop = stop or NF.gauge <= 0 else NF.trance = NF.trance - dt; stop = stop or NF.trance <= 0 end
  if stop or env0(1000) <= 0 then
    NF.gauge = math.max(0, NF.gauge); NF.trance = nil; give(NF.better and 709011 or 709001); SetVariable("AddTranceBlend", 0)
  end
end

-- Confluence : la technique ultime d'un allie permet celle de la Fossoyeuse
local ready = NF.ult_ready
function NF.ult_ready() return ready() or NF.hero == 10 and has(BASE + 362) end

local function landed()                              -- un coup vient de porter
  NF.gauge = NF.gauge + 3; table.insert(NF.hits, 1, NF.time); NF.hits[7] = nil
  if NF.hero == 9 and NF.time < (NF.linked or 0) then give(BASE + 532) end        -- Communion : les coups soignent
  if NF.trance then NF.chain = math.min(5, (NF.chain or 0) + 1); give(BASE + 390 + NF.chain) end
end

---- 5. a chaque image -------------------------------------------------------------------------------------------------
local each = {
  function()                                         -- Rodeur : grappin et sixieme sens
    if not NF.saved then
      if env0(1000) <= 1 then NF.saved = true; give(BASE + 331) else keep(BASE + 330) end
    end
    if GetVariable("AddFookShotBlend") == 1 then N.ExecFookShot() end
    if GetVariable("TimeActEditor_07") == 1 then SetVariable("AddFookShotBlendSelector", 1) end
    local fire = IsNodeActive("FookShotFire_CMSG00") == TRUE or IsNodeActive("AirFookShotFire_CMSG") == TRUE
    if not fire then NF.thrown = nil elseif not NF.thrown then NF.thrown = NF.time end
    local since = fire and NF.time - NF.thrown or 0  -- la chaine se deploie de 0,17 a 0,47 s
    if since > 0.17 and since < 0.65 and NF.hook == 0 then NF.hook = NF.hit and 21 or has(BASE + 310) and 1 or 0 end
  end,
  function()                                         -- Gardien : garde d'acier, ailes
    if IsNodeActive("DragoonJumpLand_CMSG") == TRUE then NF.wings = NF.time + 10 end
    if NF.steel then if IsGuard() == TRUE then if not has(701535) then give(701535) end else NF.steel = nil end end
  end,
  nil,
  function()                                         -- Duchesse : Repetition rejoue les coups des trois dernieres secondes
    N.ExecChangeDejavuBlend()
    if N.ExecDejavu() == TRUE then
      spend(SKILL); local n = 0
      for _, t in ipairs(NF.hits) do if NF.time - t < 3 then n = n + 1 end end
      give(BASE + 320 + n); NF.hits = {}
    end
  end,
  function()                                         -- Forban : pendant la Riposte, un coup mortel laisse un peu de vie
    if has(103020) then keep(BASE + 330) end
  end,
  function()                                         -- Revenante : l'esprit choisi arrive au milieu du geste
    for k = 0, 2 do
      if IsNodeActive("NecromanceSummon" .. (k + 1) .. "_CMSG00") == TRUE then
        if NF.calling ~= k then NF.calling = k; NF.call_at = NF.time end
        if NF.call_at and NF.time - NF.call_at > 0.57 then NF.call_at = nil; NF.called = true; NF.spirit = k; give(270000 + 1000 * k) end
        return
      elseif IsNodeActive("NecromanceSummon" .. (k + 1) .. "_Fail_CMSG00") == TRUE then
        -- Elden Ring n'accepte qu'un esprit par repos : les appels suivants levent des spectres
        if NF.calling ~= k then NF.calling = k; NF.call_at = NF.time end
        if NF.call_at and NF.time - NF.call_at > 0.57 then NF.call_at = nil; NF.last_call = NF.time; give(BASE + 524) end
        return
      end
    end
    NF.calling = nil
    if NF.spirit and IsNodeActive("NecromanceSummonReturn_CMSG00") == TRUE then give(270000 + 1000 * NF.spirit); NF.spirit = nil end
    if has(BASE + 361) then                          -- Necromancie : un ennemi tue se releve parfois
      if not NF.killed then NF.killed = true; if math.random(100) <= 35 then give(BASE + 524) end end
    else NF.killed = nil end
  end,
  residues,
  function(dt)
    if has(707060) then N.BanSprint() end
    tenacity()
    NF.beast_watch()
  end,
  function()                                         -- Erudit : analyser longtemps apporte davantage
    if IsNodeActive("PhotoShootAct_Upper Selector") == TRUE then
      if not NF.studied then NF.studied = true; give(BASE + 520 + GetVariable("IsBuffMode")) end
    else NF.studied = nil end
  end,
  trance}
NF.each = each
-- Aspects du Creuset : la bete. Nightreign cache le joueur et lui donne les commandes d'une creature (script c9997.hks) ; ici le joueur
-- prend son corps, et ces commandes sont reproduites : R1 enchaine quatre coups, R2 frappe fort, L1 rugit, L2 lance le coup final.
local BEAST = BASE + 370
local function play(n) NF.pose, NF.pose_at = n, NF.time; act0(154, HAND_RIGHT); ExecEventAllBody("W_NfBeast" .. n) end
local function beast_over() NF.beast = nil; give(BASE + 204); ExecEventAllBody("W_Idle") end
local FOLLOW = {[0] = {3000, 3005}, [2000] = {3000, 3005}, [2100] = {3000, 3005}, [3000] = {3001, 3005}, [3001] = {3002, 3005}, [3002] = {3003, 3005}, [3003] = {3000, 3005},
                [3005] = {3001, 3007}, [3007] = {3000, 3005}, [3010] = {3001, 3007}, [3015] = {3001, 3005}, [3016] = {3001, 3005}, [3017] = {3001, 3005}, [6000] = {3010, 3005}}
local JUMP, AIR = {[6110] = true, [6120] = true, [6130] = true}, {[6110] = true, [6120] = true, [6130] = true, [7000] = true}
local function beast_attack(n)
  local r1, r2 = env0(1106, ACTION_ARM_R1) == TRUE, env0(1106, ACTION_ARM_R2) == TRUE
  local l1, l2 = env0(1106, ACTION_ARM_L1) == TRUE, env0(1106, ACTION_ARM_L2) == TRUE
  if not (r1 or r2 or l1 or l2) then return false end
  if env0(1001) <= 0 then ResetRequest(); return false end
  local next = FOLLOW[n] or FOLLOW[0]; SetAIActionState()
  if AIR[n] then if r1 or r2 then play(3015); return true end return false end
  if r1 then play(next[1])
  elseif r2 then play(0 < env0(1108, ACTION_ARM_ACTION) and 20010 or next[2])       -- la technique ultime, de nouveau : fin de la forme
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
  NF.beast_seen = NF.time
  local since = NF.time - (NF.pose_at or NF.time)
  local still = n == 0 or n == 2010 or n == 2110
  if still then act0(9100) end                       -- reserve au repos : pendant une attaque, il en annule les coups
  if n < 3000 or n >= 6000 then act0(2018) end      -- elle court ou elle veut, mais frappe vers l'ennemi verrouille
  if n == 20010 or n == 3035 then                    -- le corps s'efface, puis le heros revient
    if since > (n == 3035 and 3.67 or 0.57) or env0(339, 0) == TRUE then beast_over() end
    return
  end
  if env0(202) == DAMAGE_TYPE_DEATH_FALLING then beast_over(); ExecEventAllBody("W_FallDeath"); return end
  if n == 7000 or n == 3015 or n == 3016 then
    act0(147)
    if (n ~= 3015 or since > 0.4) and (env0(201) == TRUE or n ~= 7000 and env0(200) == FALSE) then play(n == 7000 and 7400 or 3017); return end
    if n == 3015 and env0(339, 0) == TRUE then play(3016); return end
    if n == 7000 and beast_attack(n) then return end
    if since > 8 then beast_over(); ExecEventAllBody("W_FallDeath") end
    return
  end
  if env0(200) == TRUE and not (JUMP[n] and since < 0.5) then play(7000); return end
  if (NF.beast or 0) <= NF.time and n ~= 20000 and not has(707120) then play(20010); return end
  if n == 3000 or n == 3010 then act0(2001, n == 3000 and 1.2 or 0.85) end
  if n == 0 or n == 2000 or n == 2100 then SetTurnSpeed(360) else act0(2027) end
  if beast_attack(n) then return end
  if not JUMP[n] and env0(1106, ACTION_ARM_CHANGE_STYLE) == TRUE then
    local v = GetVariable("MoveSpeedLevel"); SetAIActionState(); play(v >= 0.75 and 6130 or v > 0 and 6120 or 6110); return
  end
  if env0(1106, ACTION_ARM_ROLLING) == TRUE then SetAIActionState(); play(6000); return end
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
function NF.beast_watch()
  if NF.beast_at then
    if IsNodeActive("DemonBeastStart_CMSG") ~= TRUE and NF.time - NF.beast_at > 0.3 then NF.beast_at = nil             -- interrompu
    elseif NF.time - NF.beast_at > 0.65 then                                   -- la bete surgit au milieu du rugissement
      NF.beast_at = nil; NF.beast = NF.time + 25; NF.beast_seen = NF.time; give(BEAST); give(BASE + 371); play(20000)
    end
  elseif NF.beast then
    if env0(1000) <= 1 or not has(BEAST) and NF.pose ~= 20000 then beast_over()      -- plus de vie : le heros reprend sa forme
    elseif NF.time - NF.beast_seen > 0.3 and (IsNodeActive("Idle_CMSG") == TRUE or GetVariable("LocomotionState") == 1) then play(0) end
  elseif has(BEAST) then give(BASE + 204) end
end
-- s'asseoir a un site de grace rend le Sixieme sens
for _, id in ipairs({67000, 67010, 68010, 68110}) do
  local k = "Event" .. id .. "_onUpdate"; local old = rawget(ER, k)
  if old then ER[k] = function(...) NF.saved, NF.called, NF.spirit = nil, nil, nil; return old(...) end end
end
local update = Update
function Update()
  update()
  local h = 0
  for i = 1, 10 do if has(BASE + i) then h = i; break end end
  NF.hero = h
  if NF.shown and NF.shown ~= h then for k = 202, 206 do give(BASE + k) end end       -- autre tenue : ses icones s'effacent
  NF.shown = h > 0 and h or nil
  if h == 0 then return end
  SetVariable("IndexHero", h)
  local dt = math.min(GetDeltaTime(), 0.25); NF.time = NF.time + dt
  if env0(1000) > 0 then
    local hit = has(BASE + 301)
    if hit and not NF.hit then landed() end
    NF.hit = hit
    if not NF.better or not NF.trance then NF.gauge = math.min(100, NF.gauge + dt * 0.4) end
  end
  -- icones sous les barres de vie : competence (grisee pendant la recharge) et technique ultime prete
  if NF.skill_ready() then keep(BASE + 110 + h) end
  if NF.ult_ready() then keep(BASE + 210 + h) elseif has(BASE + 210 + h) then give(BASE + 203) end
  if each[h] then each[h](dt) end
end

-- Nightreign Port : competences, techniques ultimes et passifs de Nightreign dans le script du joueur d'Elden Ring.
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
-- le sprint (quatrieme allure) n'existe que dans ces versions-la de fonctions communes : gardees pour la partie 3
local pace = {}
for _, k in ipairs({"SpeedUpdate", "ExecStop", "ExecDashTurn", "MoveStartonCancelTiming"}) do pace[k] = N[k] end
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
local function soft()          -- pas de degats de chute : de meme, deux effets qui se relaient
  if NF.time > (NF.soft_at or 0) + 0.5 then NF.soft_at = NF.time; NF.soft = NF.soft == 340 and 341 or 340; give(BASE + NF.soft) end
end
local function undying()       -- deux effets de 1,5 s donnes tour a tour : un seul laisserait une image sans protection a chaque reprise
  if NF.time < (NF.relay or 0) then return end
  NF.relay = NF.time + 0.8; NF.turn = not NF.turn; give(BASE + (NF.turn and 330 or 333))
end
NF.has = has
local direct                    -- appui lu par la DLL (Y + gachette, ou la touche du clavier) : l'acces rapide d'Elden Ring avale celui-la
local function held(a)          -- duree d'appui ; la touche d'action n'a plus a etre tenue une fois la competence partie
  local d = direct(9540, a); local t = math.max(d, env0(1108, button[a]))
  if t <= 0 then latch[a] = nil; return 0 end
  return (latch[a] or 0 < d or 0 < env0(1108, ACTION_ARM_ACTION)) and t or 0
end
local function asked(a) return direct(9541, a) > 0 or env0(1106, button[a]) == TRUE and 0 < env0(1108, ACTION_ARM_ACTION) end
-- Analyse de l'Erudit : L2 affaiblit l'ennemi, R2 soutient les siens, la competence de nouveau referme la vue. Dans Nightreign la competence a sa
-- touche ; ici L2, qui vient de l'ouvrir, conclurait aussitot : les gachettes ne comptent qu'une fois relachees
local watching = N.PhotoShootCommonFunction
function N.PhotoShootCommonFunction(...)
  if NF.view then
    if asked(SKILL) then ResetRequest(); ExecEventHalfBlend(N.Event_PhotoShootFinish, (GetHalfBlendInfo())); return TRUE end      -- lu ici : la suite efface la demande
    return watching(...)
  end
  NF.view = env0(1108, ACTION_ARM_L2) <= 0 and env0(1108, ACTION_ARM_R2) <= 0 and held(SKILL) <= 0 and not asked(SKILL)
  SetAIActionState(); SetThrowAtkInvalid(); ResetRequest(); return ExecPassiveAction(FALSE, FALL_TYPE_DEFAULT, FALSE, FALSE)
end
function N.ExecPhotoShoot()
  local l2, r2 = env0(1108, ACTION_ARM_L2) > 0, env0(1108, ACTION_ARM_R2) > 0
  if 0 < env0(1108, ACTION_ARM_ACTION) or held(SKILL) > 0 or asked(SKILL) then return FALSE end
  local mode = (l2 or env0(1106, ACTION_ARM_L2) == TRUE) and 0 or (r2 or env0(1106, ACTION_ARM_R2) == TRUE) and 1
  if not mode then return FALSE end
  SetVariable("IsBuffMode", mode); ExecEventHalfBlend(N.Event_PhotoShootAct, (GetHalfBlendInfo())); return TRUE
end
function NF.skill_ready()
  if NF.spare then return NF.hero > 0 and (NF.full_at or 0) - NF.time <= COOLDOWN[NF.hero] end      -- relique : deux usages en reserve
  return NF.hero > 0 and not has(BASE + 100 + NF.hero)
end
function NF.ult_ready() return NF.hero > 0 and NF.gauge >= 100 and not NF.due end

-- options de nightfarer.ini, lues par la DLL (native/src/lib.rs) ; sans elle, ce qui en depend est coupe
local FALL, CLIMB, RESCUE, SPIRITS, ARROWS, GAUGE, SPRINT = 0, 1, 2, 3, 4, 5, 6
local SAFE, SLOTS, RELICS, ARMOR, REST, SPELLS = 8, 9, 10, 11, 12, 13
local dll = env0(9500) == 1
function direct(id, a, used) return dll and env0(id, a == SKILL and 0 or 1, used or 0) or 0 end
for _, k in ipairs({"ResetRequest", "SetAIActionState"}) do      -- une action part, ou les demandes sont effacees : l'appui a servi
  local ours = ER[k]; ER[k] = function(...) direct(9541, SKILL, 1); direct(9541, ULTRA, 1); return ours(...) end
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
Q[411] = function() return bool(NF.landed) end       -- grappin : le heros est arrive contre l'ennemi, son elan s'arrete la
-- reliques, et « il fait nuit » : sprinter use alors l'endurance, et l'epuiser arrete le sprint. C'est toujours le cas ici, comme la course d'Elden Ring
Q[305] = function(k) return k == 627 and TRUE or FALSE end
-- heros a terre : coups a recevoir, temps restant. Seul l'ordinateur du joueur tient ce compte ; chez les autres, son corps suit ses gestes
Q[372], Q[373] = function() return NF.mine and (NF.need or 0) or 1 end, function() return NF.mine and (NF.left or 0) or 45 end
Q[1011] = function() return 1 end
Q[2012] = function() local a = dll and env0(9522) or 999; if a == 999 then return FALSE end; NF.wall = a; return TRUE end      -- contact avec un mur
Q[710], Q[711] = function() return dll and env0(9520) or 0 end, function() return dll and env0(9521) or 1 end      -- rebord a portee ; arrivee en haut
Q[412] = function() return NF.hook or 0 end        -- grappin : 0 rien, 1 decor (le heros s'y tire), 20 ennemi trop lourd (de meme), 21 ennemi (il est tire)
Q[413] = function() return 300 end
Q[375] = function() return math.max(0, (NF.wings or 0) - NF.time) end     -- ailes deployees tant que la touche est tenue
Q[383] = function() return #NF.elements end
Q[389] = function() return 1 end
Q[423], Q[424] = function() return 0 end, function() return 1000 end
Q[425] = function() return FALSE end
Q[380], Q[381], Q[376] = function(k) return bool(on(SPIRITS) and NF.spirit == k or not on(SPIRITS) and NF.called) end, function() return TRUE end,
  function(k) return NF.fell[k] and 1 or 0 end                    -- un esprit tombe au combat ne revient qu'avec la moitie de sa vie
NF.fell = {}
Q[1122] = function(a) return button[a] and held(a) or env0(1108, a) end
local engine_variable = hkbGetVariable
function N.hkbGetVariable(k) if k == "ContactWallAngle" then return NF.wall or 0 end; return engine_variable(k) end
-- effets dont Elden Ring emploie deja le numero pour autre chose (moveset.SHARED)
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
  if id == 1116 and (a == 4100 or a == 4101) then return FALSE end          -- marais et eau : Nightreign y laisse sprinter
  return env0(id, ...)
end
rawset(N, "SetSlowFeet", function()
  for _, k in ipairs({503520, 5520, 425, 426, 42312, 46328, 46329}) do if has(k) then return TRUE end end
  return FALSE
end)

---- 3. lancement : action + attaque gauche forte / droite forte, comme dans Nightreign ------------------------------
local all = function(e) SetAttackHand(HAND_RIGHT); ExecEventAllBody(e) end
local half = function(e, b) SetAttackHand(HAND_RIGHT); ExecEventHalfBlend(N[e], b) end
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
    function() NF.beast_at = NF.time; all("W_DemonBeastStart") end,
    function() all("W_JointChainStart") end,
    function() SetVariable("IsBonusUlt", bool(NF.bonus)); all("W_BlinkStakeStart") end}}
NF.start = start
-- La jauge n'est videe qu'a cet instant du geste, et de cette part (evenement 1000 de Nightreign) : interrompu avant, il ne coute rien
local COST = {[600000] = {1.87, 100}, [600100] = {1.87, 100}, [600200] = {1.87, 100}, [600005] = {0.6, 70}, [605000] = {0.63, 70}, [610000] = {1, 70}, [615000] = {0.27, 70},
              [620000] = {2.87, 100}, [620005] = {0.03, 100}, [630000] = {1.37, 100}, [635000] = {1.37, 100}, [640000] = {1.9, 100}, [650000] = {1.4, 100},
              [660000] = {2.67, 100}, [670000] = {0.6, 100}, [680000] = {2.5, 100}, [690000] = {0, 70}, [695000] = {0, 70}}
local function charge()
  if not NF.due then return end
  local n = env0(9531, 5); local cost = COST[n]
  if cost and env0(9531, 6) >= cost[1] * 1000 then NF.gauge = math.max(0, NF.gauge - cost[2]); NF.due = nil; NF.boon("ult")
  elseif n < 600000 or n >= 700000 then if NF.time - NF.due > 0.5 then NF.due = nil end end
end
local function spend(a)
  latch[a] = true; NF.last = NF.time
  if a == ULTRA then
    NF.bonus = NF.free()                                                                       -- celle qu'offre un allie ne coute rien
    if NF.bonus then NF.freed = NF.time; NF.boon("ult") elseif dll then NF.due = NF.time else NF.gauge = 0 end
    if NF.hero == 6 then act0(2002, 705010); act0(2002, BASE + 523) end
  elseif COOLDOWN[NF.hero] > 0 then
    NF.cooling = NF.time; NF.full_at = math.max(NF.full_at or 0, NF.time) + COOLDOWN[NF.hero]
    if not NF.spare then NF.full_at = NF.time + COOLDOWN[NF.hero]; act0(2002, BASE + 100 + NF.hero) end
  end
end
function NF.free() return NF.hero == 10 and has(BASE + 362) and NF.time - (NF.freed or -9) > 4.5 end
NF.spend = spend
local summon = N.ExecSummon
-- IsEnableSummonAct choisit le geste : 0, l'appel (ou le renvoi) reussit ; 1, il echoue
function N.ExecSummon()
  if on(SPIRITS) then
    if NF.time - (NF.last or -9) < 0.4 or NF.time - (NF.played or -9) < 0.5 then return FALSE end      -- un appui ne sert qu'une fois
    local k = env0(1106, ACTION_ARM_L2) == TRUE and 3 or env0(1106, ACTION_ARM_R1) == TRUE and 0 or env0(1106, ACTION_ARM_R2) == TRUE and 1 or env0(1106, ACTION_ARM_L1) == TRUE and 2
    if not k or k == 3 and not NF.spirit then return FALSE end
    local r = TRUE
    if NF.spirit == k then ExecEventHalfBlend(N.Event_NecromanceSummonReturn, GetHalfBlendInfo()) else r = summon() end       -- le meme : il repart
    if r == TRUE then NF.played = NF.time; SetVariable("IsEnableSummonAct", bool(NF.spirit ~= k and NF.fell[k])) end
    return r
  end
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
  if dll and c_Style == HAND_LEFT_BOTH then env0(9542) end          -- sinon l'arme de droite est rangee, et l'objet de la competence avec elle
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
  local hand = c_Style == HAND_LEFT_BOTH and HAND_LEFT or HAND_RIGHT          -- a une main aussi, comme dans Nightreign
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
    if direct(9540, ULTRA) > 0 and not latch[ULTRA] or direct(9540, SKILL) > 0 and not latch[SKILL] then return FALSE end      -- pas prete : ni attaque ni garde
    if NF.hero == 3 and is_guard ~= TRUE then r = shoot(r1, r2, blend); if r then return r end end
    if NF.hero == 8 and has(707060) and env0(1106, ACTION_ARM_L2) == TRUE and env0(1108, ACTION_ARM_ACTION) <= 0 and held(SKILL) <= 0 then return NF.sword() end
  end
  return attack(r1, r2, l1, l2, b1, b2, is_guard, blend, ...)
end
-- action + gachette change aussi la prise de l'arme dans Elden Ring, avant toute attaque : seuls action + RB / LB le font encore
for _, k in ipairs({"ExecHandChange", "ExecWeaponChange"}) do
  local change = ER[k]
  ER[k] = function(...)
    if NF.hero > 0 and (0 < held(SKILL) or 0 < held(ULTRA)) then return FALSE end
    return change(...)
  end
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

---- 3 bis. deplacements : sprint, saut mural, escalade, chute -------------------------------------------------------
local function runs() return NF.hero > 0 and on(SPRINT) and c_IsStealth ~= TRUE and not NF.beast end
function GetVariable(k)          -- Elden Ring ne connait que trois allures : pour ses fonctions, sprinter c'est courir vite
  local v = read(k); if v == 3 and k == "MoveSpeedIndex" then return 2 end; return v
end
for k, theirs in pairs(pace) do
  local ours = ER[k]
  ER[k] = function(...) if runs() and (k == "SpeedUpdate" or read("MoveSpeedIndex") == 3) then return theirs(...) end; return ours(...) end
end
local fire = ExecEventNoReset
function ExecEventNoReset(e) if e == "W_Jump_Land_To_Dash" and read("MoveSpeedIndex") == 3 then e = "W_Jump_Land_To_Sprint" end; return fire(e) end
local MOVING = {"NewJump LayerGenerator", "Fall_SM", "Move_Upper Selector", "HandChange_Upper_SM", "WeaponChange_Upper_SM", "Sprint180_CMSG", "Rolling_To_Sprint_Selector",
                "SprintStart_Selector", "Jump_Land_To_Sprint_Height_Selector", "FookShotFire_CMSG00", "FookShotMove_CMSG", "FookShotMoveBreak_CMSG", "DragoonJumpStart_CMSG"}
local function pacing()
  if read("MoveSpeedIndex") ~= 3 then return end
  local still = not runs() or GetVariable("MoveSpeedLevel") == 0
  if not still then still = true; for _, n in ipairs(MOVING) do if IsNodeActive(n) == TRUE then still = false; break end end end
  if still then SetVariable("MoveSpeedIndex", 0) end
end
rawset(N, "ISENABLE_WALLJUMP", nil); ISENABLE_WALLJUMP = TRUE      -- une seule copie : sinon l'appui sur un mur ne serait rearme qu'une fois par partie
-- marais et eau : la foulee reste celle de la terre ferme
local weigh, sinking = SetWeightIndex, env
local function dry(id, a, ...) if id == 1116 and (a == 4100 or a == 4101) then return FALSE end; return sinking(id, a, ...) end
function SetWeightIndex(...)
  if not runs() then return weigh(...) end
  sinking = env; env = dry; weigh(...); env = sinking
end
-- la charge lourde n'existe pas dans Nightreign : seuls la surcharge et les ralentissements empechent de grimper
rawset(N, "SetWeightIndex", function()     -- N.x = ... ecrirait dans le script d'Elden Ring
  SetWeightIndex()
  local stuck = math.mod(env0(257), 20) == WEIGHT_OVERWEIGHT or N.SetSlowFeet() == TRUE
  SetVariable("EvasionWeightIndex", stuck and EVASION_WEIGHT_INDEX_HEAVY or EVASION_WEIGHT_INDEX_LIGHT)
end)
local GRIP = {"W_Climb_Low_Start", "W_Climb_Middle_Start", "W_Climb_High_Start"}
local LEAP, WALLED = 0.4, {"WallJumpReady", "WallJumpStart", "WallJumpCancelEarly", "WallJumpCancelLate"}
local function climb(falling)   -- en l'air : prendre appui sur un mur pour monter plus haut, ou s'agripper a un rebord
  if NF.hero == 0 or not on(CLIMB) or NF.beast or ISENABLE_WALLJUMP ~= TRUE or GetVariable("JumpAttackForm") ~= 0 then return end
  local now = NF.time or 0; if now - (NF.aloft or -9) > 0.2 then NF.leapt, NF.up, NF.again = now, false, -9 end; NF.aloft = now
  -- en l'air, Elden Ring ne transmet plus la demande de saut : le second appui est lu sur la touche elle-meme, et garde un court instant
  if env0(1108, 6) <= 0 then NF.up = true elseif NF.up then NF.up, NF.again = false, now end
  NF.kick = now - NF.again < 0.3; local kicked = N.ExecWallJump() == TRUE; NF.kick = nil
  if kicked then NF.again = -9; return true end
  -- comme dans Nightreign : pas de prise avant 0,4 s de saut, ni pendant l'appui sur un mur, qui a ses propres moments (WallJumpStart_onUpdate)
  if not falling and now - NF.leapt < LEAP then return end
  for _, n in ipairs(WALLED) do if IsNodeActive(n) == TRUE then return end end
  N.SetWeightIndex()
  if GetVariable("EvasionWeightIndex") == EVASION_WEIGHT_INDEX_HEAVY or GetVariable("MoveSpeedLevel") < 0.6 or math.abs(engine_variable("TurnAngle")) >= 50 then return end
  local k = env0(9520)
  if k > 0 then hkbFireEvent(GRIP[k]); ISENABLE_WALLJUMP = FALSE; return true end
end
NF.climb = climb
-- Un autre joueur : son allure n'arrive pas par le reseau, seule sa place change. Sans quoi il court a cette vitesse-la en glissant.
local FAST, SLOW = 7.6, 6.9                       -- m/s : au-dela il sprinte, en deca il court
local function follow()
  local pace = read("MoveSpeedIndex"); if not runs() then return end
  local v = env0(9533) / 100
  if (pace == 1 or pace == 2) and v > FAST then SetVariable("MoveSpeedIndex", 3) elseif pace == 3 and v < SLOW then SetVariable("MoveSpeedIndex", 2) end
end
local jumping, looping = JumpCommonFunction, Jump_Loop_onUpdate
function JumpCommonFunction(...) if climb() then return TRUE end; return jumping(...) end
function Jump_Loop_onUpdate(...) if climb(true) then return end; return looping(...) end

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
    -- cliquer le stick en courant sprinte ; a l'arret, on s'accroupit comme dans Elden Ring
    if on(SPRINT) and c_IsStealth ~= TRUE and env0(1106, ACTION_ARM_L3) == TRUE and GetVariable("MoveSpeedLevel") > 0 then return FALSE end
    SetWeightIndex(); local v = variation(); SetVariable("RollingVariationIndex", v)
    local roll = env0(1106, ACTION_ARM_ROLLING); local r = evasion(...)
    if v == 6 and r == TRUE and roll == TRUE then NF.steel = true end               -- le geste d'ancrage est une esquive faite bouclier leve
    return r
  end
  return evasion(...)
end

-- Rodeur, Sixieme sens : le coup mortel est esquive d'une roulade ; Fossoyeuse, transe amelioree : tout coup l'est
local FATAL, TRANCE = 7, 12                           -- RollingVariationIndex de ces roulades
function NF.whole() return math.max(NF.life1 or 1, NF.life2 or 1, NF.life3 or 1) end     -- vie d'avant le coup : celle des dernieres images
local function dodge(kind)
  env0(9527, NF.whole()); ResetRequest()
  local side = env0(222)                              -- gauche, droite, devant, derriere : rouler du cote oppose
  SetVariable("EvasionWeightIndex", 0); SetVariable("RollingDirectionIndex_SelfTrans", 1)
  SetVariable("RollingDirectionIndex", 3 - math.max(0, math.min(3, side))); SetVariable("RollingVariationIndex", kind)
  ExecEventAllBody("W_Rolling"); return TRUE
end
-- Forban : en Riposte, les coups recus ne le renversent pas et chargent la version amelioree
local WEIGHT = {[DAMAGE_LEVEL_NONE] = 3, [DAMAGE_LEVEL_MINIMUM] = 3, [DAMAGE_LEVEL_SMALL] = 5, [DAMAGE_LEVEL_MIDDLE] = 15, [DAMAGE_LEVEL_LARGE] = 20, [DAMAGE_LEVEL_PUSH] = 20}
local damage = ExecDamage
function ExecDamage(...)
  if NF.beast then return FALSE end                  -- la bete ne flechit pas
  if NF.down then return FALSE end
  if NF.mine and NF.hero == 1 and not NF.saved and env0(1000) <= 1 then NF.saved = true; give(BASE + 333); return dodge(FATAL) end
  if NF.mine and NF.hero == 10 and NF.trance and NF.better and env0(1000) < NF.whole() and env0(256) == TRUE then return dodge(TRANCE) end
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

-- Executeur : dans la posture de l'epee maudite, la garde devie ; chaque parade rapporte 5, 15 ou 20 points selon le coup, et la lame se revele a 50
local engine = env
function env(id, a, ...)
  -- hauteur de chute : le script du jeu tue au-dela de 20 m a l'arrivee, et de 60 m en l'air ; 19 m donnent la plus lourde des receptions
  if id == 224 and NF.hero > 0 and not on(FALL) then return math.min(engine(id), 1900) end
  if a == nil then return engine(id) end
  if a == 102000 and id == 1116 and NF.hero == 8 and engine(1116, 707060) == TRUE then return TRUE end
  return engine(id, a, ...)
end
local parry = SetJustGuardSucceedEffect
function SetJustGuardSucceedEffect(...)
  if NF.hero == 8 and has(707060) then NF.gauge = NF.gauge + 2 * (NF.rate or 1) end
  return parry(...)
end
function NF.sword()
  local shown = has(707051)      -- lame revelee, ou encore scellee : frappe plus faible
  SetVariable("IndexDemonSwordArts", shown and 0 or 1); if shown then NF.parries = 0 end; g_ComboReset = FALSE; act0(2006, 0); ExecEventAllBody("W_DemonSwordArts"); SetAIActionState(); return TRUE
end
local fire = ExecEventAllBody
function ExecEventAllBody(event, ...)
  if NF.hero == 8 and string.sub(event, 1, 13) == "W_GuardDamage" and has(707060) then
    local side = env0(1119); SetVariable("IndexGuard", 4); SetVariable("IndexGuardDirection", side == 3 and 1 or side == 4 and 2 or 0)
  end
  return fire(event, ...)
end
local EDGE, met = {[707053] = 5, [707055] = 15, [707056] = 20}, {}      -- poses par les gestes de parade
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
local AILMENTS = {2, 5, 6, 116, 260, 436, 437}      -- poison, putrefaction, saignement, fleau, gelure, sommeil, folie
local function tenacity()
  local sick = false
  for _, k in ipairs(AILMENTS) do if env0(305, k) == TRUE then sick = true end end
  if NF.sick and not sick then give(BASE + 380); NF.boon("ability") end
  NF.sick = sick
end

-- Anachorete : absorbe un element par usage ; au troisieme, l'usage suivant lance le cocktail correspondant
local ABSORB = {706001, 706000, 706002, 706003}         -- magie, feu, foudre, sacre
local function key(list) local t = {list[1], list[2], list[3]}; table.sort(t); return t[1] * 100 + t[2] * 10 + t[3] end
local MIX = {[222] = 0, [111] = 1, [333] = 2, [444] = 3, [112] = 4, [122] = 4, [223] = 5, [233] = 5, [224] = 6, [244] = 6, [113] = 7, [133] = 7, [114] = 8, [144] = 8,
             [334] = 9, [344] = 9, [123] = 10, [124] = 11, [234] = 12, [134] = 13}
function NF.cocktail()
  local k = MIX[key(NF.elements)]; NF.elements = {}; NF.cast = k
  local tier = dll and math.max(0, math.min(10, math.floor((env0(9515) - 1) / 12))) or 0; if tier > 0 then give(BASE + 560 + tier) end
  ExecEventAllBody(string.format("W_NfCast%02d", k))
end
for k = 0, 13 do ER[string.format("NfCast%02d_onUpdate", k)] = function() N.BloodMagicStart_onUpdate() end end
local finish = ElementalAbsorptionFinish_Upper_onActivate
function ElementalAbsorptionFinish_Upper_onActivate(...)
  if NF.absorb and #NF.elements < 3 then
    NF.absorb = false; local e = dll and env0(9508, 1) or math.random(1, 4)          -- la trace laissee sur l'ennemi par le dernier degat elementaire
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

-- Fossoyeuse : la transe dure 15 s ; amelioree, elle vit sur la jauge de la technique ultime
local function trance(dt)
  local before = GetVariable("AddTranceBlend"); local was = GetVariable("IndexTranceBlend")
  N.ExecChangeTranceBlend(); N.ExecTrance()
  if before == 0 and GetVariable("AddTranceBlend") == 1 then spend(SKILL) end
  if before == 1 and was == 3 and GetVariable("IndexTranceBlend") == 0 then
    NF.better = GetVariable("IsEnhanceTrance") == 1; NF.trance = NF.better and 15 or 8; NF.full = NF.gauge; if NF.better and NF.free() then NF.freed = NF.time end; NF.chain = 0; give(NF.better and 709010 or 709000); give(NF.better and BASE + 392 or BASE + 391)
  end
  if not NF.trance then return end
  local stop = N.ExecTranceEnd() == TRUE
  NF.trance = NF.trance - dt; stop = stop or NF.trance <= 0
  if NF.better then NF.gauge = NF.full * math.max(0, NF.trance) / 15; undying() end
  if stop or env0(1000) <= 0 then
    if NF.better then NF.gauge = 0 end; NF.trance = nil; give(NF.better and 709011 or 709001); give(BASE + 204); give(BASE + 205); SetVariable("AddTranceBlend", 0)
  end
end

-- Confluence : la technique ultime d'un allie permet celle de la Fossoyeuse, une fois, dans les quatre secondes
local ready = NF.ult_ready
function NF.ult_ready() return ready() or NF.free() end

local function landed()                              -- un coup vient de porter
  if not NF.mine then NF.gauge = NF.gauge + 3 * (NF.rate or 1) end; table.insert(NF.hits, 1, NF.time); NF.hits[7] = nil; NF.boon("hit")
  if NF.trance then NF.chain = NF.chain + 1; if NF.chain == 4 then give(BASE + 393) end end
end

-- Revenante : un seul membre de la famille a la fois ; en appeler un autre renvoie le premier. L'identifiant d'un esprit est celui de sa
-- cendre ; son dernier chiffre est son niveau de renforcement, qui suit celui du heros.
local WHOLE = 60                                     -- secondes pour retrouver toute sa vie quand on n'est pas appele, ou la moitie si l'on est tombe
NF.life = {[0] = 1000, 1000, 1000}                   -- vie de chacun, en milliemes ; elle remonte tant qu'il n'est pas appele
local function heal(dt)
  for k = 0, 2 do
    if NF.spirit == k then
      local now = env0(9505)
      if now >= 0 then
        if NF.fresh == true then NF.fresh = NF.time + 1.5; env0(9548) end              -- il surgit pres de la cible verrouillee
        if NF.fresh and NF.time < NF.fresh and now > 0 then env0(9506, math.max(1, math.floor(NF.life[k])))      -- le jeu lui rend toute sa vie en l'installant : insister
        else NF.fresh = nil; NF.life[k] = now; if now == 0 then NF.fell[k] = true end end
      end
    else
      NF.life[k] = math.min(1000, NF.life[k] + dt * (NF.fell[k] and 500 or 1000) / WHOLE); if NF.life[k] >= 500 then NF.fell[k] = nil end
    end
  end
end
local function dismiss()                             -- sans esprit present, la meme demande en appellerait un
  if NF.spirit and env0(9503) ~= 0 then env0(9504, NF.sent) end; NF.spirit = nil
end
local function kin() return NF.hero == 6 and on(SPIRITS) and NF.spirit and not NF.fell[NF.spirit] end
local function rally()                               -- l'esprit rejoint un heros a terre et le releve a force de coups
  if not kin() or NF.fresh or NF.clock < (NF.watched or 0) then return end
  NF.watched = NF.clock + 0.25
  local blow = NF.clock > (NF.strikes or 0)
  if env0(9547, (NF.down and 1 or 0) + (blow and 2 or 0)) == 2 and blow then NF.strikes = NF.clock + 2.2 end
end
local function family_effect(k) return 270000 + 1000 * k + math.max(0, math.min(10, math.floor((env0(9515) - 1) / 12))) end
function NF.family()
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
  if not gesture then NF.calling, NF.call_at = nil end                                     -- un seul appel par geste ; interrompu, il ne vaut rien
  if NF.spirit and IsNodeActive("NecromanceSummonReturn_CMSG00") == TRUE then dismiss() end
  if NF.want and env0(9503) == 0 then
    NF.asked = NF.asked or NF.time
    if env0(9504, family_effect(NF.want)) == 1 then NF.spirit, NF.want, NF.came = NF.want, nil, NF.time; NF.fresh = true; NF.sent = family_effect(NF.spirit)
    elseif NF.time - NF.asked > 1.5 then NF.want = nil end                                 -- pas la place : l'appel echoue comme avec une cendre
  elseif NF.spirit and NF.time - NF.came > 4 and env0(9503) == 0 then NF.spirit = nil; NF.calling = nil end
  rally()
end

-- Heros a terre. Tant qu'un allie est debout, un heros sans vie rampe au lieu de mourir, et ses allies le relevent en le frappant. Seul, ou
-- si tous sont a terre, on meurt comme dans Elden Ring. Un effet donne aux autres joueurs n'arrive jamais chez eux : chaque ordinateur ne
-- s'occupe que de son heros, et la DLL regarde ce que font les autres (native/src/allies.rs).
-- La chute depend du coup recu, comme dans Nightreign. DamageState ne vaut que 0, ou 4 pour le feu : 1 a 3 sont ses vraies morts,
-- dont l'animation vide la vie et affiche « Vous avez peri ».
local BLOWS = {[4] = 2, [7] = 2, [6] = 4, [9] = 7}      -- tres fort ou petit souffle, projection, vers le haut
local function collapse()
  local kind, state, element = 0, 0, env0(285)
  if element == 25 then kind = 10
  elseif env0(265) == TRUE then kind = 3
  elseif BLOWS[env0(236)] then kind = BLOWS[env0(236)]
  elseif element == DAMAGE_ELEMENT_POISON or element == DAMAGE_ELEMENT_BLIGHT then kind = 8
  elseif element == DAMAGE_ELEMENT_FIRE then state = 4 end
  SetVariable("IndexNearDeath", kind); SetVariable("DamageState", state); SetVariable("DamageDirection", env0(222)); ExecEventAllBody("W_NearDeathStart")
end
local function rescue(dt, blessed)
  if NF.dying then
    if env0(1000) <= 0 or NF.time > NF.dying then NF.dying = nil else give(BASE + 332) end
    return
  end
  if NF.down then
    undying(); NF.left = NF.left - dt
    if NF.allies > 0 or kin() then NF.alone = 0 else NF.alone = (NF.alone or 0) + dt end        -- un allie peut manquer un instant (chargement, esprit deplace)
    if NF.alone > 1.5 then NF.left = 0 end
    local blows = env0(9531, 1)
    if blows > 0 then NF.struck = NF.time
    elseif NF.need > 0 and NF.time - NF.struck > 3 then NF.struck = NF.time - 1.5; NF.need = math.min(3 * (NF.falls or 1), NF.need + 1) end      -- sans aide, la jauge remonte
    NF.need = NF.need - blows
    if blessed then NF.need = 0 end                                            -- Marche immortelle : la Revenante releve d'un coup ses allies
    if IsNodeActive("NearDeathEnd_CMSG") == TRUE then NF.down = nil; NF.dying = NF.time + 4
    elseif IsNodeActive("NearDeathRevival_CMSG") == TRUE then NF.down = nil; give(BASE + 331) end
    return
  end
  local immortal = has(705000) or has(705010)
  if immortal and env0(1000) <= 1 then env0(9527, 2) end                         -- sauf : le prochain coup, une fois l'effet fini, le mettra a terre
  if NF.allies > 0 or kin() then                                                -- son esprit suffit a relever la Revenante
    if env0(1000) <= 1 and not immortal and not NF.beast then
      NF.falls = math.min(3, (NF.falls or 0) + 1); NF.down, NF.need, NF.left, NF.struck = true, 3 * NF.falls, 45, NF.time; NF.alone = 0; env0(9531, 1)
      collapse(); return
    end
    undying()
  end
end
-- Ce que la technique d'un allie apporte au heros de cet ordinateur
local PACT, HEIR = BASE + 623, BASE + 632            -- reliques de la Revenante et de l'Erudit
local function gifts()
  local h, march = NF.hero, env0(9531, 3) > 0
  if march and not NF.down then give(705000); give(BASE + 331) end                                  -- Marche immortelle
  if h == 10 and env0(9531, 2) > 0 then give(BASE + 362) end                                        -- Confluence
  if on(RELICS) then
    if env0(9531, 9, PACT) > 0 then give(7031202) end                                               -- reliques des allies
    if env0(9531, 9, HEIR) > 0 then give(7036301) end
  end
  return march
end
local LYING = {"NearDeathIdle_CMSG", "NearDeathMove_CMSG", "NearDeathStart_CMSG", "NearDeathRevival_CMSG", "NearDeathEnd_CMSG"}
local function lying() for _, n in ipairs(LYING) do if IsNodeActive(n) == TRUE then return true end end end

---- 4 bis. reliques, reliquaire, armures (tools/relics.py) ---------------------------------------------------------
-- Un effet tenu est permanent : pose quand il manque, retire par la DLL quand plus rien ne le demande.
local HELD, WISH = {}, {}
local function want(id) if id > 0 then WISH[id] = true end end
local function drop(id) return env0(9516, id) end
local function renew(id) drop(id); give(id) end
-- effets tenus tant que la relique est portee : 10 x heros + palier. Ceux de BASE + 65x sont des etats dont dependent des attaques deja presentes
-- dans les animations ; elles remplacent l'attaque ordinaire, dont l'etat (INSTEAD) est alors retire a mesure que le geste le pose.
local HOLD = {[13] = BASE + 651, [21] = BASE + 652, [22] = BASE + 653, [23] = BASE + 654, [24] = BASE + 655, [33] = BASE + 656, [41] = BASE + 671, [44] = BASE + 657,
              [52] = BASE + 671, [53] = BASE + 658, [54] = BASE + 659, [62] = BASE + 660, [93] = BASE + 662, [103] = BASE + 663}
local INSTEAD = {[22] = 7010001, [33] = 7010601, [54] = 7310002}
local MALUS = {[24] = 8760200, [34] = 6840100, [44] = BASE + 673, [54] = 8761100, [64] = BASE + 674, [94] = 6851200}
local worn = {}
function NF.relic(tier) return worn[tier] end
function NF.burden(h)
  if not on(RELICS) then for k = 1, 4 do worn[k] = false end
  elseif NF.clock >= (NF.weighed or 0) then for k = 1, 4 do worn[k] = h > 0 and has(BASE + 595 + 4 * h + k) end end
  for k = 1, 4 do local i = INSTEAD[10 * h + k]; if worn[k] and i and has(i) then drop(i) end end
  if NF.mine and has(BASE + 640) then if not NF.poured then NF.poured = true; env0(9514, options[SLOTS]); NF.weighed = 0 end else NF.poured = nil end
  if NF.clock < (NF.weighed or 0) then return end
  NF.weighed = NF.clock + 0.25; WISH = {}
  if NF.mine then for slot = 0, options[SLOTS] - 1 do for j = 0, 4 do want(env0(9517, slot, j)) end end end
  NF.spare = worn[4] and (h == 1 or h == 3)
  NF.rate = worn[4] and (h == 1 or h == 10) and 0.85 or 1                                  -- « Chargement de la jauge de technique ultime reduit »
  if h > 0 then
    if on(SAFE) then want(BASE + 650) end
    if on(ARMOR) and NF.mine then local t = math.max(0, math.min(10, math.floor((env0(9515) - 1) / 12))); if t > 0 then want(BASE + 570 + t) end end
    for k = 1, 4 do if worn[k] then want(HOLD[10 * h + k] or 0); want(MALUS[10 * h + k] or 0) end end
    if h == 6 then
      if worn[1] and NF.spirit then want(7220001); want(7220002) end
      if worn[3] and (NF.spirit or (NF.allies or 0) > 0) then want(BASE + 661) end          -- seule, la Revenante y perdrait sa vie pour rien
    elseif h == 8 and worn[4] and has(707060) then want(7034402) end
  end
  for id in pairs(WISH) do HELD[id] = true; keep(id) end
  for id in pairs(HELD) do if not WISH[id] then HELD[id] = nil; drop(id) end end
end
local LAST = {[30030] = true, [30040] = true, [30050] = true, [32030] = true, [32040] = true, [32050] = true, [35030] = true, [35040] = true, [35050] = true}
local boons = {
  {hook = function() if worn[1] then renew(BASE + 670) end; if worn[2] then NF.gauge = math.min(100, NF.gauge + 18 * NF.rate) end end},
  {},
  {ult = function() if worn[2] then renew(7034702) end end},
  {ult = function() if worn[1] then NF.coin = NF.time + 12.5 end end,
   kill = function() if worn[1] and NF.time < (NF.coin or 0) then renew(7032704) end end,
   hit = function()                                  -- le dernier coup d'un enchainement a la dague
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
-- Double de la Duchesse (native/src/phantom.rs) : la DLL lui dit quelle attaque rejouer, par le numero de son geste
local HANDS = {[30] = "Right", [32] = "Both", [35] = "Dual"}
function NF.phantom()
  local n = env0(9551); if n < 0 then return false elseif n == 0 then return true end
  local hand, k = HANDS[math.floor(n / 1000)] or "Right", math.mod and math.mod(n, 1000) or n % 1000
  local what = "Light" .. (math.floor(k / 10) + 1)
  if k >= 500 and k < 600 then what = k < 510 and "Heavy1End" or "Heavy2End"
  elseif k >= 200 and k < 300 then what = hand == "Right" and "LightDash" or "Dash" elseif k >= 60 then what = "Light1" end
  ExecEventAllBody("W_Attack" .. hand .. what); return true
end
local function deeds()                                -- ennemi tue ; ennemi analyse pour la premiere fois
  if has(BASE + 361) then if not NF.slain then NF.slain = true; NF.boon("kill") end else NF.slain = nil end
  if NF.hero == 9 and worn[2] and NF.clock > (NF.counted or 0) then NF.counted = NF.clock + 0.5; for _ = 1, env0(9518) do give(BASE + 672) end end
end

---- 5. a chaque image -------------------------------------------------------------------------------------------------
local each = {
  function(dt)                                       -- Rodeur : grappin et sixieme sens
    if not NF.saved then
      if env0(1000) > 1 then NF.fatal = nil; undying()
      else                                           -- l'esquive part d'ExecDamage ; prise, chute ou poison ne passent pas par la
        NF.fatal = NF.fatal or NF.time; if not dll or NF.time - NF.fatal > 0.2 then NF.saved = true; give(BASE + 331) else undying() end
      end
    end
    if GetVariable("AddFookShotBlend") == 1 then N.ExecFookShot() end
    if GetVariable("TimeActEditor_07") == 1 then SetVariable("AddFookShotBlendSelector", 1) end
    local fire = IsNodeActive("FookShotFire_CMSG00") == TRUE or IsNodeActive("AirFookShotFire_CMSG") == TRUE
    if not fire then NF.thrown = nil elseif not NF.thrown then NF.thrown = NF.time end
    local since = fire and NF.time - NF.thrown or 0  -- la chaine se deploie de 0,17 a 0,47 s
    if since > 0.17 and since < 0.65 and NF.hook == 0 then
      -- l'ennemi vise passe avant le decor derriere lui ; 20 et 21 viennent de la DLL, selon sa taille
      local prey = NF.mine and (NF.hit or has(BASE + 310) or since > 0.35) and env0(9534) or 0
      NF.hook = prey > 0 and prey or NF.hit and 21 or has(BASE + 310) and 1 or 0
    end
    -- une seule fois par lancer
    if NF.thrown and (NF.hook or 0) ~= 0 and NF.thrown - (NF.caught or -9) > 1 then NF.caught = NF.thrown; NF.boon("hook") end
    if dll and NF.hook == 20 and NF.mine then
      local n = env0(9531, 5); if n == 500010 or n == 505010 then NF.landed = env0(9538, env0(9531, 6), dt * 10000) == 1 or NF.landed
      elseif n == 500015 or n == 505015 then env0(9538, env0(9531, 6), 0) end
    end
  end,
  function()                                         -- Gardien : garde d'acier, ailes
    if IsNodeActive("DragoonJumpLand_CMSG") == TRUE then NF.wings = NF.time + 10 end
    if NF.steel then if IsGuard() == TRUE then if not has(701535) then give(701535) end else NF.steel = nil end end
  end,
  nil,
  function()                                         -- Duchesse : Repetition inflige de nouveau la moitie des degats des trois dernieres secondes
    N.ExecChangeDejavuBlend()
    if N.ExecDejavu() == TRUE then
      spend(SKILL); local n = 0
      if NF.mine then env0(9537, NF.floor or 0, NF.relic(3) and 60 or 0)
      else for _, t in ipairs(NF.hits) do if NF.time - t < 3 then n = n + 1 end end end
      give(BASE + 320 + n); NF.hits = {}
    end
  end,
  function()                                         -- Forban : pendant la Riposte, un coup mortel laisse un peu de vie
    if has(103020) then undying() end
  end,
  function(dt)                                       -- Revenante : l'esprit choisi arrive au milieu du geste
    if on(SPIRITS) then heal(dt); NF.family()
    else
      for k = 0, 2 do
        local good = IsNodeActive("NecromanceSummon" .. (k + 1) .. "_CMSG00") == TRUE
        if good or IsNodeActive("NecromanceSummon" .. (k + 1) .. "_Fail_CMSG00") == TRUE then
          -- sans la DLL, Elden Ring n'accepte qu'un esprit par repos : les appels suivants levent des spectres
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
    if env0(9550, 35) ~= 1 and has(BASE + 361) then  -- Necromancie : un ennemi tue se releve parfois ; a plusieurs, ou sans la DLL, un spectre le remplace
      if not NF.killed then NF.killed = true; if math.random(100) <= 35 then give(BASE + 524) end end
    else NF.killed = nil end
  end,
  residues,
  function(dt)
    if has(707060) then N.BanSprint() end
    tenacity(); edge()
    NF.beast_watch()
  end,
  function()                                         -- Erudit : analyser longtemps apporte davantage (native/src/powers.rs)
    if IsNodeActive("PhotoShootAct_Upper Selector") == TRUE then
      if not NF.studied then NF.studied = true; if not dll then give(BASE + 520 + GetVariable("IsBuffMode")) end; NF.boon("study", GetVariable("IsBuffMode")) end
    else NF.studied = nil end
  end,
  trance}
NF.each = each
-- Aspects du Creuset : la bete. Nightreign cache le joueur et lui donne les commandes d'une creature (script c9997.hks) ; ici le joueur
-- prend son corps, et ces commandes sont reproduites : R1 enchaine quatre coups, R2 frappe fort, L1 rugit, L2 lance le coup final.
local BEAST = BASE + 370
local function play(n) if n == 20000 or n == 3030 then NF.boon("roar") end; NF.pose, NF.pose_at = n, NF.time; act0(154, HAND_RIGHT); ExecEventAllBody("W_NfBeast" .. n) end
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
-- son tir unique ne vide pas le carquois
for _, k in ipairs({"LongBowSnipeStart_onUpdate", "LongBowSnipeCancelEarly_onUpdate"}) do
  local old = ER[k]
  ER[k] = function(...) NF.drawn = NF.time; return old(...) end
end
-- la stele du Forban porte a son sommet celui qui la dresse, et les allies qui se trouvaient la (elle leur donne l'effet 704100)
local raising = RockWallAttackStart_onUpdate
function RockWallAttackStart_onUpdate(...)
  if dll and NF.mine and NF.time - (NF.raised or -9) > 1 then NF.boon("raise") end
  if dll then NF.raised = NF.time; if env0(9524, 0) == 1 then NF.lofty = NF.time + 0.2 end end
  return raising(...)
end
local falling = ExecFallStart
function ExecFallStart(...)                            -- quitter le sol avec la stele n'est pas une chute
  if NF.lofty and NF.time < NF.lofty then return FALSE end
  return falling(...)
end
local function hoisted()
  local blessed = has(704100)
  if blessed and not NF.blessed then NF.lifted = NF.time end
  NF.blessed = blessed
  if NF.lifted and NF.time - (NF.raised or -9) > 0.3 and (NF.time - NF.lifted > 0.8 or env0(9524, 1) == 1) then NF.lifted = nil end
end
-- un repos rend le Sixieme sens
function NF.rested(long)
  NF.saved, NF.called, NF.falls = nil, nil, nil; NF.fell = {}; NF.life = {[0] = 1000, 1000, 1000}
  if NF.spirit then if long then NF.want = nil; dismiss() else env0(9506, 1000) end end
end
-- assis a un site de grace : ces gestes n'ont pas tous leur fonction dans le script du jeu
local REPOSE = {[67000] = true, [67010] = true, [67011] = true, [68010] = true, [68011] = true, [68110] = true, [68111] = true}
function NF.sitting()
  if REPOSE[env0(9531, 5)] then if not NF.seated then NF.rested(true) end; NF.seated = NF.clock
  elseif NF.seated and NF.clock - NF.seated > 0.5 then NF.seated = nil end
end
-- Sorts portes par le baton ou le sceau (native/src/spells.rs), comme dans Nightreign : l'attaque legere de la main qui le tient lance le premier,
-- la lourde le second. Les sorts memorises restent la : ils precedent ceux du catalyseur dans la liste, et la legere lance celui qui y est choisi.
do
  local HEAVY, ASKS = {[ACTION_ARM_MAGIC_R] = ACTION_ARM_R2, [ACTION_ARM_MAGIC_L] = ACTION_ARM_L2}, {[1106] = true, [1108] = true, [1122] = true}
  local engine = env
  function env(id, a, ...)      -- le script d'Elden Ring ne lance un sort que par l'attaque legere : pour le second, la lourde en tient lieu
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
-- affichage de Nightreign, dessine par la DLL (native/src/hud.rs) : une valeur par numero
local function drawn() return dll and on(GAUGE) end
for _, k in ipairs({"ModeStart", "ModeLoop", "Summon1", "Summon2", "Summon3", "SummonReturn"}) do      -- lyre en main : les noms s'affichent
  local n = "Necromance" .. k .. "_Upper_onUpdate"; local old = rawget(ER, n)
  if old then ER[n] = function(...) NF.lyre = NF.time; return old(...) end end
end
function NF.hud(h)
  local function put(k, v) env0(9530, k, math.floor(v)) end
  local skill = 1000
  if NF.trance and not NF.better then skill = 1000 * NF.trance / 8
  elseif not NF.skill_ready() then skill = math.max(0, math.min(999, 1000 * (1 - ((NF.full_at or NF.time) - NF.time - (NF.spare and COOLDOWN[h] or 0)) / COOLDOWN[h]))) end
  put(1, skill); put(2, NF.ult_ready() and 1000 or math.min(999, NF.gauge * 10)); put(15, NF.free() and 1 or 0)
  if h == 7 then
    for k = 1, 3 do put(3 + k, NF.elements[k] or 0) end
    put(18, GetVariable("IsLockon") == true and env0(9508, 0) or 0)                     -- le cercle entoure le point de verrouillage : rien sans lui
    put(7, #NF.elements == 3 and MIX[key(NF.elements)] + 1 or 0)
  elseif h == 6 then
    local ready = 0; for k = 0, 2 do put(9 + k, NF.life[k]); if not NF.fell[k] then ready = ready + 2 ^ k end end
    put(16, ready); put(8, NF.spirit and 1 or 0); put(12, NF.time - (NF.lyre or -9) < 0.15 and 1 or 0)
  end
  put(13, NF.down and NF.need or 0); put(17, NF.falls or 0); put(14, 1000 * (NF.left or 0) / 45)
  put(0, h)                     -- en dernier : le reste est a jour
end
local update = Update
function Update()
  update()
  local h = 0
  for i = 1, 10 do if has(BASE + i) then h = i; break end end
  NF.hero = h
  if dll then     -- fleches infinies : du tir demande a son depart (la fleche est comptee quelques images apres), jamais quand on prend un objet
    if env0(1108, ACTION_ARM_R1) > 0 or env0(1108, ACTION_ARM_R2) > 0 then NF.drawn = NF.time end
    if env0(1106, ACTION_ARM_USE_ITEM) == TRUE then NF.drawn = nil end
    local shooting = NF.drawn and NF.time - NF.drawn < 1.5 or NF.shot and NF.time - NF.shot < 1.5
    -- Artisanat : l'objet que l'Erudit vient d'utiliser gagne de l'experience
    if env0(1106, ACTION_ARM_USE_ITEM) == TRUE then NF.used = NF.time end
    env0(9528, h == 9 and (NF.used and NF.time - NF.used < 3 and 2 or 1) or 0)
    env0(9507, h == 3 and on(ARROWS) and (shooting and 2 or 1) or 0)
  end
  if NF.shown and NF.shown ~= h then for k = 202, 206 do give(BASE + k) end end       -- autre tenue : ses icones s'effacent
  if not dll or NF.shown ~= (h > 0 and h or nil) then choose() end
  NF.shown = h > 0 and h or nil
  -- Chaque ordinateur compte lui-meme les blessures partagees (Communion) et celles que retient la marque d'Oeil percant : les effets poses sur
  -- un ennemi sont connus de toute la partie, pas ce que la DLL en deduit. Vaut aussi pour un joueur d'une classe d'Elden Ring.
  local lost = 0; NF.clock = (NF.clock or 0) + math.min(GetDeltaTime(), 0.25); NF.mine = dll and env0(9529) == 1
  if NF.mine then
    local floor = env0(9531, 7) > 0 and 1 or 0; NF.floor = floor; NF.allies = env0(9531, 0)
    env0(9535, floor); NF.gauge = NF.gauge + env0(9546) / 100 * (NF.rate or 1)           -- la jauge se charge avec les degats
    if NF.clock > (NF.shared or 0) + 0.1 then NF.shared = NF.clock; lost = env0(9509, floor) end
    env0(9526, floor)
  end
  if dll and not NF.mine and NF.phantom() then return end                               -- le double n'a ni competence ni jauge
  if dll then NF.burden(h) end
  if NF.mine then NF.sitting(); NF.spells(h) end
  -- repos rapide : la DLL soigne et remplit les fioles pres d'un site de grace decouvert, sans ennemi a cote ; s'asseoir reste le repos long
  if NF.mine and on(REST) and NF.clock > (NF.sought or 0) then NF.sought = NF.clock + 0.25; if env0(9543) == 1 then NF.rested(); give(BASE + 675) end end
  if h == 0 then return end
  SetVariable("IndexHero", h)
  local dt = math.min(GetDeltaTime(), 0.25); NF.time = NF.time + dt
  NF.life3, NF.life2, NF.life1 = NF.life2, NF.life1, env0(1000)
  if env0(1000) > 0 then
    local hit = has(BASE + 301)
    if hit and not NF.hit then landed() end
    NF.hit = hit
    if not NF.better or not NF.trance then NF.gauge = math.min(100, NF.gauge + dt * 0.4 * (NF.rate or 1)) end
  end
  if ISENABLE_WALLJUMP ~= TRUE and env0(201) == TRUE then ISENABLE_WALLJUMP = TRUE end
  if NF.mine then
    if NF.kept ~= h then NF.kept = h; local g = env0(9532, h, -1); if g > NF.gauge * 10 then NF.gauge = g / 10 end; env0(9536, 9) end      -- jauge d'avant le repos ou le voyage
    charge(); deeds(); env0(9532, h, math.floor(NF.gauge * 10))
    local march = gifts(); if on(RESCUE) then rescue(dt, march) end
    local n = env0(9531, 5)
    env0(9536, (n >= 202400 and n < 202500 or NF.down) and 0 or env0(201) == TRUE and 1 or env0(200) == TRUE and 2 or 0)
    pacing()
  elseif dll then NF.down = lying(); follow()
  else pacing() end
  if dll then hoisted() end
  if not on(FALL) then soft(); if dll then env0(9523) end end
  if lost > 0 and NF.hits[1] and NF.time - NF.hits[1] < 0.5 then give(BASE + 532) end
  -- icones sous les barres de vie : competence (grisee pendant la recharge) et technique ultime prete
  if not drawn() then
    if NF.skill_ready() then keep(BASE + 110 + h) end
    if NF.ult_ready() then keep(BASE + 210 + h) elseif has(BASE + 210 + h) then give(BASE + 203) end
  end
  if each[h] then each[h](dt) end
  if drawn() then NF.hud(h) end
end

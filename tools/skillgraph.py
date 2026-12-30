"""Grafts the states of Nightreign's skills and ultimate arts into Elden Ring's behavior graph.

Both graphs have the same structure: states are copied as they are, with their selectors, transitions and
settings. Only the numbers change (events, variables, animations), specific to each file.
Nightreign's animations a900-a909 take categories 290-299, free in Elden Ring (a900 is used for dialogues there).
"""
import re, struct
from tagfile import Tagfile

SHIFT = {900 + k: 290 + k for k in range(10)}
DAGGER = 857                   # The Duchess's Magical Dagger (856 in Nightreign, taken in Elden Ring)
# common animations (a000) specific to Nightreign: the Duchess's backstep, claw shot jump, dodges,
# cursed sword guard and parries, the Guardian's heavy guard -> category 289
HEAVY = {160, 19160, 19450, 19460, 19470, 19560, 19570, 20440, 20441, 20442, 20443, 23080}
SWORD = {170, 19070, 19170, 23070}
COMMON = {*SWORD, 27060, 27070, 202060, 202061, 202062, 202021, 202022, 202023, *range(27150, 27314), *range(19480, 19497), *HEAVY}
# movement specific to Nightreign, absent from Elden Ring: they keep their number (sprint, wall jump, climbing, downed hero, spiritsprings)
NATIVE = {20300, 20301, 20302, 20310, 20320, 20330, 22300, 26260, 202155, 202165, 202175, 202156, 202166, 202176, 202185, *range(202400, 202404), 202410, 202411, 202420,
          *range(202070, 202081), 202450, 202460, 202470, 202471, 202480, 202481, 202490, 17302, 17022, 17032, 17342, 17013, 17023, 17033, 17043, *range(17350, 17354), 17360, 17370, 17430, 17440,
          17460, 17470, 17600, 17650, 17651, 18300, 20500, 70020, 70021,
          5, *(n + k for n in range(99200, 99300, 10) for k in (0, 5, 6)), 99350, 99355, 99356}        # standing posture of each hero, laid over the ordinary one: body, left leg, right leg
# the Recluse's cocktails: casts a525-a538 -> 382-395, in the order of COCKTAILS (skilldata.py)
CASTS = {525 + k: 382 + k for k in range(14)}
CAST, STEPS = 45010, (40080, 40081, 40082, 40083)        # and the lightning steps of cocktail 8002
CMSG, CLIP, SM, STATE = "CustomManualSelectorGenerator", "hkbClipGenerator", "hkbStateMachine", "hkbStateMachine::StateInfo"
INFO, ARRAY, BIND = "hkbStateMachine::TransitionInfo", "hkbStateMachine::TransitionInfoArray", "hkbVariableBindingSet::Binding"
STRINGS, DATA = "hkbBehaviorGraphStringData", "hkbBehaviorGraphData"

# states to graft: {common state machine: states specific to Nightreign}
STATES = {
    "Master_SM": ["Ultra", "Skill", "SprintStart", "NearDeath"],
    "Stop_SM": ["Sprint180", "SprintStop"],
    "StopHalfBlend_SM": ["SprintStopHalfBlend"],
    "Evasion_SM": ["Rolling_To_Sprint"],
    "Lower_SM": ["AttackArrowBoth_Lower", "FookShotFire_Walk", "Necromance", "ElementalAbsorption_Lower", "DemonSwordStance", "PhotoShoot"],
    "Upper_SM": ["AttackArrowBoth_Upper", "FookShotFire_Walk_Upper", "Necromance_Upper", "ElementalAbsorption_Upper", "DemonSwordStance_Upper", "PhotoShoot_Upper"],
    "Attack_SM": ["AttackArrowBoth"],
    "AttackRight_SM": ["AttackRightBackStepCancel"], "AttackBoth_SM": ["AttackBothBackStepCancel"], "AttackLeft_SM": ["AttackLeftBackStepCancel"],
    "BackStep StateMachine": ["LadyBackStep", "LadyBackStep2"],
    "NewJump StateMachine": ["Jump_FookShot", "WallJumpReady", "WallJumpStart", "WallJumpCancelEarly", "WallJumpCancelLate", "Climb_High_Start", "Climb_High_End",
                             "Climb_Middle_Start", "Climb_Middle_End", "Climb_Low_Start", "Jump_Land_To_Sprint",
                             "SuperJump", "SuperJumpLoop"],
}
# layers added over the whole body ("weight" field tied to the variable)
BLENDS = ("AddFookShotBlend", "AddDemonSwordModeBlend", "AddDejavuBlend", "AddTranceBlend")
# gaits absent from Elden Ring -> the closest one
WALK = {20030: 20020, 20031: 20021, 20032: 20022, 20033: 20023, 20130: 20120, 20131: 20121, 20132: 20122, 20133: 20123,
        20230: 20220, 20240: 20200,
        20140: 20100, 20141: 20101, 20142: 20102, 20143: 20103}

class Graph:
    def __init__(self, t):
        self.t, self.off = t, {}
        o, i = self.offsets(STRINGS), t.objects(STRINGS)[0]
        self.lists = {k: t.at(i, o[k]) for k in ("eventNames", "variableNames", "animationNames")}
        self.events, self.vars, self.anims = ([t.text(p) for p in t.pointers(t.pointer(self.lists[k]))] for k in self.lists)
        self.machines = {}
        for i in t.objects(SM): self.machines.setdefault(self.name(i), i)

    def offsets(self, kind):
        if kind not in self.off: self.off[kind] = self.t.offsets(kind)
        return self.off[kind]
    def ptr(self, i, f): return self.t.pointer(self.t.at(i, self.offsets(self.t.kind(i))[f]))
    def int(self, i, f): return struct.unpack_from("<i", self.t.data, self.t.at(i, self.offsets(self.t.kind(i))[f]))[0]
    def name(self, i): return self.t.text(self.ptr(i, "name"))
    def states(self, machine): return {self.name(i): i for i in self.t.pointers(self.ptr(self.machines[machine], "states"))}
    def wildcards(self, machine):
        w = self.ptr(self.machines[machine], "wildcardTransitions")
        return self.ptr(w, "transitions") if w else 0
    def bindings(self, owner):
        """[(field, variable)]"""
        b = self.ptr(owner, "variableBindingSet")
        if not b: return []
        rows, o, size = self.ptr(b, "bindings"), self.offsets(BIND), self.t.size(self.t.items[self.ptr(b, "bindings")][0] & 0xFFFFFF)
        return [(self.t.text(self.t.pointer(self.t.at(rows, k * size + o["memberPath"]))),
                 self.vars[struct.unpack_from("<i", self.t.data, self.t.at(rows, k * size + o["variableIndex"]))[0]]) for k in range(self.t.items[rows][2])]

TOWARDS = 202430        # kick off a wall with the stick held towards it: move 202420, whose path steers back to the wall (see leap in skills.py)
def towards(nr):
    """Nightreign plays 202420 whether the stick is released or held towards the wall, as its engine steers the body: here, two moves."""
    t = nr.t; name = lambda c: t.text(nr.ptr(c, "animationName")); o, c = nr.offsets(CMSG), nr.offsets(CLIP)
    held = [i for i in t.objects(CMSG) if re.match(r"WallJumpStart_(F_F|B_B|L_L|R_R)_CMSG", nr.name(i))]; assert len(held) == 4 and all(nr.int(i, "animId") == 202420 for i in held)
    clip = t.pointers(nr.ptr(next(i for i in held if "F_F" in nr.name(i)), "generators"))[0]
    assert name(clip) == "a000_202420" and sum(clip in t.pointers(nr.ptr(i, "generators")) for i in t.objects(CMSG)) == 1
    struct.pack_into("<Q", t.data, t.at(clip, c["animationName"]), t.string(f"a000_{TOWARDS}", nr.ptr(clip, "animationName")))
    for i in held:
        struct.pack_into("<i", t.data, t.at(i, o["animId"]), TOWARDS); struct.pack_into("<Q", t.data, t.at(nr.ptr(i, "generators")), clip)

class Fix:
    """Adapts each copied object to Elden Ring's numbers."""
    def __init__(self, er, nr, known):
        self.er, self.nr, self.known, self.done = er, nr, known, {}
        self.event = {n: k for k, n in enumerate(er.events)}; self.new_events = []
        self.var = {n: k for k, n in enumerate(er.vars)}; self.new_vars = []
        self.anim = {n.replace("/", "\\").rsplit("\\", 1)[-1][:-4].lower(): k for k, n in enumerate(er.anims)}; self.new_anims = []
        self.selectors, self.clips, self.dropped = [], [], set()
        nt = nr.t; o = nr.offsets(CLIP)
        self.wanted = {i: self.rename(nt.text(nr.ptr(i, "animationName"))) for i in nt.objects(CLIP)}

    @staticmethod
    def rename(clip):
        n = clip[1:4]
        if n == "000" and clip[5:].isdigit() and int(clip[5:]) in COMMON: return "a289" + clip[4:]
        if n.isdigit() and int(n) in CASTS: return f"a{CASTS[int(n)]}{clip[4:]}"
        return f"a{SHIFT[int(n)]}{clip[4:]}" if n.isdigit() and int(n) in SHIFT else clip

    def skip(self, i):
        if i in self.wanted and not self.playable(self.wanted[i]):
            self.dropped.add(self.wanted[i]); return 0
        return None

    def playable(self, clip): return clip in self.known or self.walk(clip) in self.known
    @staticmethod
    def walk(clip):
        n = int(clip[5:]) if clip[5:].isdigit() else -1
        if n == 27040: return "a289_027060"
        return f"{clip[:5]}{WALK[n]:06}" if n in WALK else clip

    def number(self, table, new, names, k):
        if k < 0: return k
        n = names[k]
        if n not in table: table[n] = len(table); new.append(n)
        return table[n]
    def ev(self, at): self.put(at, self.number(self.event, self.new_events, self.nr.events, self.get(at)))
    def get(self, at): return struct.unpack_from("<i", self.er.t.data, at)[0]
    def put(self, at, v): struct.pack_into("<i", self.er.t.data, at, v)

    def __call__(self, kind, at, new):
        er = self.er
        o = er.offsets(kind) if kind[:3] == "hkb" or kind[:6] == "Custom" else {}
        if kind == INFO:
            self.ev(at + o["eventId"])
            for f in ("triggerInterval", "initiateInterval"): self.ev(at + o[f]); self.ev(at + o[f] + 4)
        elif kind == SM:
            for f in ("eventToSendWhenStateOrTransitionChanges", "returnToPreviousStateEventId", "randomTransitionEventId", "transitionToNextHigherStateEventId",
                      "transitionToNextLowerStateEventId"): self.ev(at + o[f])
            assert self.get(at + o["syncVariableIndex"]) == -1
        elif kind == "hkbManualSelectorGenerator":
            for f in ("sentOnClipEnd", "endOfClipEventId"): self.ev(at + o[f])
        elif kind == CMSG:
            self.ev(at + o["endEvent"]); er.t.data[at + 198] = 0; self.selectors.append(new)
            n = self.get(at + o["animId"])
            if n in WALK: self.put(at + o["animId"], WALK[n])
        elif kind == BIND:
            if er.t.data[at + o["bindingType"]] == 0:
                self.put(at + o["variableIndex"], self.number(self.var, self.new_vars, self.nr.vars, self.get(at + o["variableIndex"])))
        elif kind == CLIP: self.clips.append(new)
        elif kind == STATE:
            for f in ("enterNotifyEvents", "exitNotifyEvents"): assert not er.t.pointer(at + o[f])

def add_rows(t, field, raw, count, source=None, first=0):
    """Extends an array of structures; `source` = (original position in t.data) to copy the pointers."""
    i = t.pointer(field); head, o, n = t.items[i]; size = t.size(head & 0xFFFFFF)
    new = t._append(head, bytes(t.data[o:o + size * n]) + raw, n + count); at = t.items[new][1]
    for kind, rows in t.patches.items():
        rows += [q - o + at for q in rows if o <= q < o + size * n]
    struct.pack_into("<Q", t.data, field, new)
    return at + size * n

def dodges(t, er, nr, fix):
    """Each hero's own dodges: Nightreign's selector, which contains Elden Ring's, takes its place."""
    ours, theirs = er.states("Evasion_SM"), nr.states("Evasion_SM"); o = er.offsets(CMSG)["generators"]
    for name in ("Rolling", "Rolling_Selftrans"):
        source = nr.t.pointers(nr.ptr(nr.ptr(theirs[name], "generator"), "generators"))
        field = t.at(er.ptr(ours[name], "generator"), o); assert len(source) == t.items[t.pointer(field)][2] == 1
        struct.pack_into("<Q", t.data, t.at(t.pointer(field)), t.graft(nr.t, source, fix)[0])

def sprint(t, er, nr, fix):
    """Running has three gaits (walk, run, fast run); Nightreign has a fourth, the sprint."""
    kind = "hkbManualSelectorGenerator"; o = er.offsets(kind)["generators"]; named = lambda g: {g.name(i): i for i in reversed(g.t.objects(kind))}        # originals come before copies
    ours, theirs = named(er), named(nr)
    for name in ("MoveFront_Upper_Selector", "MoveFront_motion_Selector", "MoveFront_Selector"):
        field = t.at(ours[name], o); more = nr.t.pointers(nr.ptr(theirs[name], "generators"))[3:]; assert len(t.pointers(t.pointer(field))) == 3 and more
        t.extend(field, t.graft(nr.t, more, fix))
    # Nightreign has two loads (normal, overloaded), Elden Ring three (light, normal, heavy); when overloaded, it already forbids running
    for i in t.objects(kind):
        field = t.at(i, o); both = t.pointers(t.pointer(field))
        if "Weight" not in er.name(i) or len(both) != 2: continue
        t.extend(field, both[:1]); struct.pack_into("<Q", t.data, t.at(t.pointer(field), 8), both[0])

def parries(t, er, nr, fix):
    """Hits taken while guarding with the cursed sword (IndexGuard = 4): perfect parry, or plain guard."""
    o = er.offsets("hkbManualSelectorGenerator")["generators"]; ours, theirs = er.states("GuardDamage_SM"), nr.states("GuardDamage_SM")
    for name in ("GuardDamageSmall", "GuardDamageMiddle", "GuardDamageLarge"):
        technical = nr.t.pointers(nr.ptr(nr.ptr(theirs[name], "generator"), "generators"))[4]; assert "Technical" in nr.name(technical)
        for state, source in zip((name + "_JustGuard", name), nr.t.pointers(nr.ptr(technical, "generators"))):
            field = t.at(er.ptr(ours[state], "generator"), o); assert len(t.pointers(t.pointer(field))) == 4
            t.extend(field, t.graft(nr.t, [source], fix))

BEHIND = (30900, 30901, 30902, 30903, 30904)       # attack from behind the shield: Nightreign gives it to halberds too (a038)

def heavy(t, er, nr, fix):
    """The Guardian's heavy guard (Steel Guard): index 5 of the guard selectors, 4 of the attack behind the shield, 6 of the stance walks.
    The guard of the Executor's cursed sword: index 6 of the guard selectors, 7 of the stance walks."""
    kind = "hkbManualSelectorGenerator"; o = er.offsets(kind)["generators"]
    theirs = {}
    for i in nr.t.objects(kind): theirs.setdefault(nr.name(i), i)
    kids = lambda name: nr.t.pointers(nr.ptr(theirs[name], "generators"))
    high = lambda i: "High" in nr.name(i); sword = lambda i: "DemonSword" in nr.name(i)
    def blade(name):          # Nightreign has none for running, which the stance forbids: the walk's
        for n in (name, name.replace("Run", "Walk").replace("Dash", "Walk")):
            if n in theirs and len(kids(n)) > 4 and sword(kids(n)[4]): return kids(n)[4]
    first, er.vars = er.vars, er.vars + fix.new_vars          # the steps before this one have added some
    own = [(i, er.name(i), {v for _, v in er.bindings(i)}) for i in t.objects(kind)]; done, swords = [], 0; er.vars = first
    for i, name, tied in own:
        field = t.at(i, o); mine = t.pointers(t.pointer(field)); new = None
        if "IndexGuardStyle" in tied and len(mine) < 6:       # elsewhere, the ordinary pose stands in: an index beyond the end would crash
            more = kids(name)[5] if name in theirs and len(kids(name)) > 5 else 0
            drawn = blade(name)
            new = mine[:1] * (5 - len(mine)) + [t.graft(nr.t, [i], fix)[0] if i else mine[0] for i in (more, drawn)]; done += [name] if more else []; swords += bool(drawn)
        elif "IndexGuard" in tied and name == "GuardBreak_Selector":
            assert len(mine) == 4 and high(kids(name)[3]); new = t.graft(nr.t, [kids(name)[4], kids(name)[3]], fix); done.append(name)
        elif "StanceMoveType" in tied and name == "StanceMove_Selector":
            assert len(mine) == 6 and high(kids(name)[8]) and sword(kids(name)[9]); new = t.graft(nr.t, kids(name)[8:10], fix); done.append(name)
        elif "IndexAttackWhileGuard" in tied and name in theirs:
            assert len(mine) == 4 and high(kids(name)[3]); new = t.graft(nr.t, [kids(name)[3]], fix); done.append(name)
        if new: t.extend(field, new)
    ours, states = er.states("GuardDamage_SM"), nr.states("GuardDamage_SM")
    for name in ("GuardDamageSmall", "GuardDamageMiddle", "GuardDamageLarge"):
        source = nr.t.pointers(nr.ptr(nr.ptr(states[name], "generator"), "generators"))[3]; assert high(source), nr.name(source)
        for state in (name + "_JustGuard", name):
            field = t.at(er.ptr(ours[state], "generator"), o); assert len(t.pointers(t.pointer(field))) == 5      # after parries()
            t.extend(field, t.graft(nr.t, [source], fix))
    assert swords == 17, swords
    text = lambda g, c: g.t.text(g.ptr(c, "animationName")); og = er.offsets(CMSG)["generators"]
    clips = {nr.int(i, "animId"): c for i in nr.t.objects(CMSG) if nr.name(i).startswith("AttackRightWhileGuard")
             for c in nr.t.pointers(nr.ptr(i, "generators")) if c and text(nr, c).startswith("a038")}
    for i in [i for i in t.objects(CMSG) if er.name(i).startswith("AttackRightWhileGuard")]:
        field = t.at(i, og); n = er.int(i, "animId")
        if n in clips and not any(text(er, c).startswith("a038") for c in t.pointers(t.pointer(field)) if c): t.extend(field, t.graft(nr.t, [clips[n]], fix))
    return done

# the Executor's beast (see beast.py): its animations become states NfBeast<number>; true: looping
BEAST = 396
BEAST_MOVES = {0: True, 2000: True, 2010: False, 2100: True, 2110: False, 3000: False, 3001: False, 3002: False, 3003: False, 3005: False, 3007: False, 3010: False,
               3015: False, 3016: True, 3017: False, 3030: False, 3035: False, 6000: False, 6110: False, 6120: False, 6130: False, 7000: True, 7400: False,
               20000: False, 20010: False}
ADDED = [(f"NfCast{k:02}", cat, CAST, False) for k, cat in enumerate(CASTS.values())] + [(f"NfBeast{n}", BEAST, n, loop) for n, loop in BEAST_MOVES.items()]

def casts(t, er, fix):
    """One state per cocktail (NfCast00...) and per beast animation, copy of the single-animation state of Bloodboon."""
    o, c, s, info = er.offsets(CMSG), er.offsets(CLIP), er.offsets(STATE), er.offsets(INFO)
    machine = next(i for i in t.objects(SM) if er.name(i) == "BloodMagic_SM")
    states = lambda: t.pointers(er.ptr(machine, "states"))
    model = next(i for i in states() if er.name(i) == "BloodMagicStart"); number = lambda i: struct.unpack_from("<i", t.data, t.at(i, s["stateId"]))[0]
    text = t.pointer(t.at(model, s["name"])); node = er.ptr(model, "generator"); clip = t.pointers(er.ptr(node, "generators"))[0]
    holder = er.ptr(machine, "wildcardTransitions"); field = t.at(holder, er.offsets(ARRAY)["transitions"])
    size = t.size(t.items[t.pointer(field)][0] & 0xFFFFFF)
    rows = [t.at(t.pointer(field), k * size) for k in range(t.items[t.pointer(field)][2])]
    model_row = next(r for r in rows if struct.unpack_from("<i", t.data, r + info["toStateId"])[0] == number(model))
    raw, effect = bytes(t.data[model_row:model_row + size]), t.pointer(model_row + info["transition"])
    first, new = max(map(number, states())) + 1, []
    pointers = lambda signature: t.patches[next(k for k in t.patches if t.signature(k) == signature)]
    for k, (name, cat, anim, loop) in enumerate(ADDED):
        state, select, play = t.clone(model), t.clone(node), t.clone(clip)
        put = lambda i, f, v: struct.pack_into("<Q", t.data, t.at(i, f), v)
        put(state, s["name"], t.string(name, text)); put(state, s["generator"], select); struct.pack_into("<i", t.data, t.at(state, s["stateId"]), first + k)
        put(select, o["name"], t.string(name + "_CMSG", text)); struct.pack_into("<i", t.data, t.at(select, o["animId"]), anim); t.data[t.at(play, c["mode"])] = loop
        array = t.pointer(t.at(select, o["generators"])); own = t._append(t.items[array][0], struct.pack("<Q", play), 1)
        pointers("T*<hkbGenerator>").append(t.at(own)); put(select, o["generators"], own)
        put(play, c["animationName"], t.string(f"a{cat}_{anim:06}", text)); fix.clips.append(play)
        event = "W_" + name; fix.event[event] = len(fix.event); fix.new_events.append(event)
        place = add_rows(t, field, raw, 1); struct.pack_into("<Q", t.data, place + info["transition"], effect)
        if effect: pointers("T*<hkbTransitionEffect>").append(place + info["transition"])
        struct.pack_into("<i", t.data, place + info["eventId"], fix.event[event]); struct.pack_into("<i", t.data, place + info["toStateId"], first + k)
        new.append(state)
    t.extend(t.at(machine, er.offsets(SM)["states"]), new)

def graft(er_tag, nr_tag, known):
    """Returns (report). `known`: playable animations (already in Elden Ring or added)."""
    er, nr = Graph(er_tag), Graph(nr_tag); towards(nr); t, fix = er.t, Fix(er, nr, known)
    own = {(er.name(i), er.int(i, "animId")): t.pointers(er.ptr(i, "generators")) for i in t.objects(CMSG)}          # Elden Ring selectors, before any addition
    report = []
    for machine, names in STATES.items():
        theirs, ours, target = nr.states(machine), er.states(machine), er.machines[machine]
        assert not set(names) & set(ours)
        o = er.offsets(STATE)["stateId"]
        ids = {struct.unpack_from("<i", t.data, t.at(i, o))[0] for i in ours.values()}
        mine = {struct.unpack_from("<i", nr.t.data, nr.t.at(theirs[n], o))[0] for n in names}
        assert not ids & mine, (machine, ids & mine, sorted(ids)[-5:])
        copies = t.graft(nr.t, [theirs[n] for n in names], fix)
        t.extend(t.at(target, er.offsets(SM)["states"]), copies)
        # "wildcard" transitions leading to these states
        rows = nr.wildcards(machine); oi = nr.offsets(INFO); size = nr.t.size(nr.t.items[rows][0] & 0xFFFFFF) if rows else 0
        for k in range(nr.t.items[rows][2] if rows else 0):
            at = nr.t.at(rows, k * size)
            if struct.unpack_from("<i", nr.t.data, at + oi["toStateId"])[0] not in mine: continue
            effect, condition = nr.t.pointer(at + oi["transition"]), nr.t.pointer(at + oi["condition"])
            assert not condition
            here = t.graft(nr.t, [effect], fix)[0]
            holder = er.ptr(target, "wildcardTransitions")
            place = add_rows(t, t.at(holder, er.offsets(ARRAY)["transitions"]), bytes(nr.t.data[at:at + size]), 1)
            struct.pack_into("<Q", t.data, place + oi["transition"], here)
            kind = next(k2 for k2 in t.patches if t.signature(k2) == "T*<hkbTransitionEffect>")
            if here: t.patches[kind].append(place + oi["transition"])
            fix(INFO, place, 0)
        report.append(f"{machine} : {len(names)}")
    # additive layers
    blend = lambda g: next(i for i in g.t.objects("hkbBlenderGenerator") if g.name(i) == "Master Blend")
    children = [c for c in nr.t.pointers(nr.ptr(blend(nr), "children")) if any(v in BLENDS and f == "weight" for f, v in nr.bindings(c)) or nr.name(nr.ptr(c, "generator")) == "UniqueIdleBlend"]
    assert len(children) == len(BLENDS) + 1
    layers = t.graft(nr.t, children, fix); t.extend(t.at(blend(er), er.offsets("hkbBlenderGenerator")["children"]), layers)
    # the standing postures do not move: Elden Ring counts them in the hero's movement, which halved the speed of walking, running and sprinting
    weight = er.offsets("hkbBlenderGeneratorChild")["worldFromModelWeight"]
    still = [c for c in layers if er.name(er.ptr(c, "generator")) == "UniqueIdleBlend"]; assert len(still) == 1
    struct.pack_into("<f", t.data, t.at(still[0], weight), 0.0)
    dodges(t, er, nr, fix); sprint(t, er, nr, fix); parries(t, er, nr, fix); done = heavy(t, er, nr, fix); casts(t, er, fix)
    report += ["dodges, 14 cocktails, the beast", "heavy guard: " + ", ".join(done)]
    # selectors: remove the missing animations
    oc, empty = er.offsets(CMSG), []
    for i in fix.selectors:
        field = t.at(i, oc["generators"]); arr = t.pointer(field); all_ = t.pointers(arr); keep = [p for p in all_ if p]
        # jump attacks: the same as after an ordinary jump. One selector has the same name but another number in the two games: the number decides
        name, n = er.name(i), er.int(i, "animId")
        ours = (own.get((name, n)) or next((g for (k, x), g in own.items() if x == n and k.startswith("JumpAttack") and "Both" in k), [])) if any(k == name for k, _ in own) and name.startswith("JumpAttack") else []
        if ours: keep = [t.clone(p) for p in ours]
        elif len(keep) == len(all_): continue
        if not keep:       # state without animation, unused in Nightreign: rest pose
            clip = t.clone(next(c for c in t.objects(CLIP) if t.text(er.ptr(c, "animationName")) == "a000_000000")); keep = [clip]; empty.append(er.name(i))
        head, o, _ = t.items[arr]
        kind = next(k for k in t.patches if t.signature(k) == "T*<hkbGenerator>")
        gone = set(range(o, o + 8 * len(all_), 8)); t.patches[kind] = [q for q in t.patches[kind] if q not in gone]
        new = t._append(head, struct.pack(f"<{len(keep)}Q", *keep), len(keep))
        t.patches[kind] += range(t.items[new][1], t.items[new][1] + 8 * len(keep), 8)
        struct.pack_into("<Q", t.data, field, new)
    # animation names and numbers
    c, model = er.offsets(CLIP), t.pointers(t.pointer(er.lists["animationNames"]))[0]
    folder = er.anims[0][:er.anims[0].index("a000\\")]
    for i in fix.clips:
        clip = Fix.rename(t.text(er.ptr(i, "animationName")))
        clip = clip if clip in known else Fix.walk(clip)
        if clip not in fix.anim: fix.anim[clip] = len(fix.anim); fix.new_anims.append(f"{folder}{clip[:4]}\\{clip}.hkx")
        for f, text in (("name", f"{clip}.hkx"), ("animationName", clip)): struct.pack_into("<Q", t.data, t.at(i, c[f]), t.string(text, model))
        struct.pack_into("<h", t.data, t.at(i, c["animationInternalId"]), fix.anim[clip])
    assert len(fix.anim) == len(er.anims) + len(fix.new_anims) < 1 << 15
    if fix.new_anims: t.extend(er.lists["animationNames"], [t.string(n, model) for n in fix.new_anims])
    # new events and variables
    od, me = er.offsets(DATA), t.objects(DATA)[0]
    if fix.new_events:
        t.extend(er.lists["eventNames"], [t.string(n, model) for n in fix.new_events])
        add_rows(t, t.at(me, od["eventInfos"]), b"\0" * 4 * len(fix.new_events), len(fix.new_events))
    if fix.new_vars:
        t.extend(er.lists["variableNames"], [t.string(n, model) for n in fix.new_vars])
        nd = nr.t.objects(DATA)[0]
        def rows(get, size): return b"".join(bytes(nr.t.data[get + size * nr.vars.index(n):][:size]) for n in fix.new_vars)
        for f in ("variableInfos", "variableBounds"):
            src = nr.t.pointer(nr.t.at(nd, od[f])); size = nr.t.size(nr.t.items[src][0] & 0xFFFFFF)
            assert nr.t.items[src][2] == len(nr.vars) and t.items[t.pointer(t.at(me, od[f]))][2] == len(er.vars), f
            add_rows(t, t.at(me, od[f]), rows(nr.t.at(src), size), len(fix.new_vars))
        a, b = nr.t.pointer(nr.t.at(nd, od["variableInitialValues"])), t.pointer(t.at(me, od["variableInitialValues"]))
        ov = t.offsets("hkbVariableValueSet")["wordVariableValues"]
        src = nr.t.pointer(nr.t.at(a, ov)); size = nr.t.size(nr.t.items[src][0] & 0xFFFFFF)
        assert nr.t.items[src][2] == len(nr.vars) and t.items[t.pointer(t.at(b, ov))][2] == len(er.vars)
        add_rows(t, t.at(b, ov), rows(nr.t.at(src), size), len(fix.new_vars))
    if empty: report.append("without animation: " + ", ".join(empty))
    report.append(f"{len(fix.clips)} clips, {len(fix.new_anims)} animations, {len(fix.new_events)} events, {len(fix.new_vars)} variables; "
                  f"{len(fix.dropped)} animations without an equivalent left out")
    return report, fix

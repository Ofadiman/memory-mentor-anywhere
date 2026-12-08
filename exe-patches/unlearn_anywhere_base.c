/*
 * Code for the .h5mod section that unlearn_anywhere_base.py adds to the base game's H5_Game.exe
 * (Heroes of Might and Magic V without expansions). Built with `unlearn_anywhere_base.py build`:
 * gcc -m32 compiles it freestanding and ld links it to run at 0x1383000, the section's address.
 * Addresses and offsets are documented in docs/exe-patching.md ("Base game").
 *
 * Double-clicking a skill on the hero screen's skills page, or a skill or ability on its
 * abilities page, asks for confirmation when the game's rules allow unlearning it, naming it and
 * its price (as in Tribes of the East: 500 gold times the square root of the hero's level, rounded
 * up). On "yes" it takes the gold from the hero's owner, lowers the entry by one level (an ability
 * has one level), undoes its one-time effects, recalculates the hero and redraws the pages. Without
 * enough gold it says so instead.
 *
 * The section starts with two jumps at fixed addresses that the patch targets:
 * 0x1383000 register_hook, 0x1383005 dialog_hook.
 */

#include "unlearn_anywhere_base_skills.h"

#define THISCALL __attribute__((thiscall))
#define FASTCALL __attribute__((fastcall))
#define CDECL __attribute__((cdecl))

typedef struct {
    int *begin, *end, *cap;
} IntVec;

typedef struct {
    int level, id;
} Entry;

/* The game's wide strings (nstl::basic_string<wchar_t>, 2-byte characters). */
typedef unsigned short wchar;
typedef struct {
    wchar *begin, *end, *capacity;
} WString;

/* Game functions. */
#define game_free ((void(CDECL *)(void *))0x5e40c0)
#define point_from_message ((void *(FASTCALL *)(void *point, void *message))0xe39890)
#define skill_record ((char *(FASTCALL *)(int id))0xc4da20) /* type at +0x48 */
#define hero_recalc_movement ((void(THISCALL *)(void *hero, int))0xced280)
#define hero_recalc_5 ((void(THISCALL *)(void *hero, int))0xced150)
#define hero_max_mana ((int(THISCALL *)(void *hero))0xced0c0)
#define hero_after_learn ((void(THISCALL *)(void *hero))0xcee930)
#define hero_changed ((void(THISCALL *)(void *hero))0xcb6ba0)
#define screen_redraw_pages ((void(THISCALL *)(void *screen))0x850d90)
/* The hero screen's message box (as for dismissing a hero, 0x84db10): callback object, id passed back
   to the callback's first virtual function (0x8e8aa0 for the screen) on "yes", button style, ?,
   header text, body text, ?. */
#define message_box ((void(FASTCALL *)(void *callback, unsigned id, int, int, void *, void *, int))0x7c9870)
#define UNLEARN_DIALOG 0x4d4d4101u
/* Builds the name of skill `id` at `level` (1 based) into `out`, a new wide string (ret 4). */
#define skill_name ((WString * (FASTCALL *)(WString * out, int id, int level))0xc4da30)

/* Virtual functions. `I` is the hero's interface pointer (vtable 0x101aaf4), the hero object is I - 0x1c. */
#define VFN(obj, offset, type) ((type)((*(void ***)(obj))[(offset) / 4]))
#define hero_skills(I, out) VFN(I, 0x168, void(THISCALL *)(void *, IntVec *))(I, out)
#define hero_perks_of(I, skill, out) VFN(I, 0x16c, void(THISCALL *)(void *, int, IntVec *))(I, skill, out)
#define hero_level_of(I, id) VFN(I, 0x15c, int(THISCALL *)(void *, int))(I, id)
#define hero_owner(I) VFN(I, 0, void *(THISCALL *)(void *))(I) /* the player, IPlayer interface */
#define hero_level(I) VFN(I, 0x20, int(THISCALL *)(void *))(I)  /* used by the script function GetHeroLevel */
#define player_resources(P) VFN(P, 0xd8, int *(THISCALL *)(void *))(P) /* 7 amounts, gold last */
#define player_spend(P, cost) VFN(P, 0xe0, void(THISCALL *)(void *, int *))(P, cost)
#define hero_add_stat(I, stat, amount) VFN(I, 0x1a8, void(THISCALL *)(void *, int, int))(I, stat, amount)
#define widget_hit(w, point) VFN(w, 0x5c, char(THISCALL *)(void *, void *))(w, point)

#define HERO_VTABLE 0x101aaf4
#define FIELD(obj, offset, type) (*(type *)((char *)(obj) + (offset)))

static void free_vec(IntVec *v) {
    if (v->begin) game_free(v->begin);
}

static Entry *find_entry(void *I, int id) {
    for (Entry *e = FIELD(I, 0x78, Entry *); e != FIELD(I, 0x7c, Entry *); e++)
        if (e->id == id) return e;
    return 0;
}

static int learned(void *I, int id) {
    Entry *e = find_entry(I, id);
    return e && e->level > 0;
}

/* The hero's class, from its class skill (Training, Gating, ...), or -1. */
static int hero_class(void *I) {
    for (int id = FIRST_CLASS_SKILL; id < FIRST_CLASS_SKILL + CLASS_COUNT; id++)
        if (learned(I, id)) return id - FIRST_CLASS_SKILL;
    return -1;
}

/* Does the learned ability `other` need `id` for this hero's class (any class if unknown)? */
static int needs(int other, int id, int cls) {
    for (const PerkDependency *d = PERK_DEPENDENCIES; d->perk; d++)
        if (d->perk == other && d->needs == id && (cls < 0 || d->hero_class == cls)) return 1;
    return 0;
}

static int can_unlearn(void *I, int id) {
    if (id <= 0 || id >= SKILL_COUNT) return 0;
    Entry *e = find_entry(I, id);
    if (!e || e->level <= 0) return 0;
    int type = SKILL_TYPE[id];
    if (type == TYPE_SKILL) {
        if (id >= FIRST_CLASS_SKILL && id < FIRST_CLASS_SKILL + CLASS_COUNT) return 0;
        int abilities = 0;
        for (Entry *x = FIELD(I, 0x78, Entry *); x != FIELD(I, 0x7c, Entry *); x++)
            if (x->level > 0 && x->id > 0 && x->id < SKILL_COUNT && SKILL_TYPE[x->id] != TYPE_SKILL &&
                BASIC_SKILL[x->id] == id)
                abilities++;
        return abilities < e->level;
    }
    if (type == TYPE_CLASS_PERK || type == TYPE_UNIQUE_PERK) return 0;
    int cls = hero_class(I);
    for (Entry *x = FIELD(I, 0x78, Entry *); x != FIELD(I, 0x7c, Entry *); x++)
        if (x->level > 0 && needs(x->id, id, cls)) return 0;
    return 1;
}

/* Undo what the learn function (0xced5e0) did once for this id. */
static void undo_effects(void *I, int id) {
    void *hero = (char *)I - 0x1c;
    switch (id) {
    case 4:
    case 0x80: hero_recalc_movement(hero, 0); break;
    case 5: hero_recalc_5(hero, 0); break;
    case 0x19: FIELD(hero, 0x138, int) = hero_max_mana(hero); break;
    case 0x4f:
    case 0x92: hero_add_stat(I, 2, -2); break;
    case 0x51:
    case 0x57:
    case 0x77:
    case 0x7f: hero_add_stat(I, 3, -2); break;
    case 0x65: hero_add_stat(I, 2, -1); break;
    case 0x73: hero_add_stat(I, 1, -2); break;
    case 0x83: hero_add_stat(I, 0, -2); break;
    }
}

/* Removes the list entries for which drop(I, entry, id) is true; returns how many. */
static int erase_entries(void *I, int (*drop)(void *, Entry *, int), int id) {
    Entry *out = FIELD(I, 0x78, Entry *), *end = FIELD(I, 0x7c, Entry *);
    for (Entry *e = out; e != end; e++)
        if (!drop(I, e, id)) *out++ = *e;
    int removed = end - out;
    FIELD(I, 0x7c, Entry *) = out;
    return removed;
}

static int valid(int id) {
    return id > 0 && id < SKILL_COUNT;
}

/* Entries at level 0 are abilities the hero may be offered at a level up (the game adds them when
   their skill or prerequisites are learned). A skill at level 0 is never in the list: the level up
   offers only skills that aren't in it, so a skill left at 0 could never be learned again. */
static int dead_entry(void *I, Entry *e, int unused) {
    (void)unused;
    if (e->level > 0 || !valid(e->id)) return 0;
    if (SKILL_TYPE[e->id] == TYPE_SKILL) return 1;
    return !learned(I, BASIC_SKILL[e->id]); /* an offer whose skill is gone */
}

/* After unlearning ability `id`: level-0 offers of abilities that need it go, as in Tribes of the
   East's unlearn (0xc29090 there). */
static int offer_needing(void *I, Entry *e, int id) {
    return e->level <= 0 && valid(e->id) && needs(e->id, id, hero_class(I));
}

/* Tidies the list as Tribes of the East's unlearn does. Also repairs heroes changed by earlier
   versions of this patch, which left unlearned skills at level 0. */
static int tidy(void *I, int unlearned) {
    int removed = erase_entries(I, dead_entry, 0);
    if (valid(unlearned) && SKILL_TYPE[unlearned] != TYPE_SKILL) removed += erase_entries(I, offer_needing, unlearned);
    return removed;
}

static void recalculate(void *screen, void *I) {
    void *hero = (char *)I - 0x1c;
    hero_after_learn(hero);
    hero_changed(hero);
    screen_redraw_pages(screen);
}

static int unlearn(void *screen, void *I, int id) {
    if (!can_unlearn(I, id)) return 0;
    find_entry(I, id)->level--;
    undo_effects(I, id);
    tidy(I, id);
    recalculate(screen, I);
    return 1;
}

static int hit(void *widget, void *point) {
    return widget && widget_hit(widget, point);
}

/* Skills page (object at screen + 0x58c, filled by 0x85a670): slot i, 12 bytes from +4, shows the
   i-th id of hero_skills; its first widget is the slot's frame, the one TotE's hit test (0x75d830) uses. */
static int skill_at(void *page, void *I, void *point) {
    int found = 0;
    IntVec skills = {0, 0, 0};
    hero_skills(I, &skills);
    void **slot = FIELD(page, 4, void **), **slots_end = FIELD(page, 8, void **);
    for (int *s = skills.begin; s < skills.end && slot < slots_end; s++, slot += 3)
        if (skill_record(*s) && hit(slot[0], point)) {
            found = *s;
            break;
        }
    free_vec(&skills);
    return found;
}

/* Abilities page (object at screen + 0x5ac, filled by 0x859b40): row r of 0x14 bytes shows the r-th
   skill of hero_skills after the first, skipping type 3; +4 is the skill's icon and +8/+0xc a
   vector of slots for that skill's learned abilities, in hero_perks_of order. */
static int perk_at(void *page, void *I, void *point) {
    int found = 0;
    IntVec skills = {0, 0, 0};
    hero_skills(I, &skills);
    char *row = FIELD(page, 4, char *), *rows_end = FIELD(page, 8, char *);
    for (int *s = skills.begin + 1; s < skills.end && row < rows_end && !found; s++) {
        char *record = skill_record(*s);
        if (!record || FIELD(record, 0x48, int) == 3) continue;
        if (hit(FIELD(row, 4, void *), point)) {
            found = *s;
            break;
        }
        IntVec perks = {0, 0, 0};
        hero_perks_of(I, *s, &perks);
        void **slot = FIELD(row, 8, void **), **slots_end = FIELD(row, 0xc, void **);
        for (int *p = perks.begin; p < perks.end && slot < slots_end; p++) {
            if (hero_level_of(I, *p) <= 0) continue;
            if (hit(*slot, point)) {
                found = *p;
                break;
            }
            slot++;
        }
        free_vec(&perks);
        row += 0x14;
    }
    free_vec(&skills);
    return found;
}

/* A smart-pointer target the game checks before use: non-null and with a live reference count. */
static int alive(void *object) {
    return object && *(int *)((char *)object + 8 + (*(int **)((char *)object + 4))[1]) >= 0;
}

/* A text of the screen's related-texts table (HeroScreen.(WindowRelatedTexts).xdb), by name: the
   table's wide string, or 0. */
static WString *related_text(void *screen, const char *name) {
    const char *end = name;
    while (*end) end++;
    struct {
        const char *begin, *end, *capacity;
    } key = {name, end, end};
    char *table = FIELD(screen, 0xa0, char *) + 4;
    table += (*(int **)table)[2];
    return VFN(table, 0x100, WString *(THISCALL *)(void *, void *))(table, &key);
}

/* Price of unlearning, as in Tribes of the East (0xc29020 there): 500 gold times the square root of
   the hero's level, rounded up, at least 500. */
static int price(void *I) {
    int level = hero_level(I), root = 1;
    while (root * root < level) root++;
    return 500 * root;
}

static int gold(void *player) {
    return player ? player_resources(player)[6] : 0;
}

/* The message text: `template` with <value=skill_name> and <value=price> filled in. */
static wchar message[1024];
static WString message_text;

static int starts_with(const wchar *at, const wchar *end, const char *text) {
    for (; *text; text++, at++)
        if (at >= end || *at != (wchar)*text) return 0;
    return 1;
}

static int length(const char *text) {
    int n = 0;
    while (text[n]) n++;
    return n;
}

static WString *format(const WString *template, const WString *name, int amount) {
    int n = 0, max = sizeof message / sizeof *message - 1;
    for (const wchar *c = template ? template->begin : 0; c && c < template->end;) {
        if (starts_with(c, template->end, "<value=skill_name>")) {
            for (const wchar *x = name->begin; x < name->end && n < max; x++) message[n++] = *x;
            c += length("<value=skill_name>");
        } else if (starts_with(c, template->end, "<value=price>")) {
            wchar digits[12];
            int d = 0;
            do digits[d++] = '0' + amount % 10;
            while ((amount /= 10) && d < 12);
            while (d && n < max) message[n++] = digits[--d];
            c += length("<value=price>");
        } else if (n < max) {
            message[n++] = *c++;
        } else {
            break;
        }
    }
    message[n] = 0;
    message_text.begin = message;
    message_text.end = message_text.capacity = message + n;
    return &message_text;
}

/* The entry waiting for the player's answer. */
static struct {
    void *screen, *I;
    int id, price;
} pending;

/* Handler for win_left_button_dblclk, registered on the hero screen. */
THISCALL char on_double_click(void *screen, void *message) {
    void *I = FIELD(screen, 0x1b0, void *);
    if (!I || *(unsigned *)I != HERO_VTABLE) return 0;
    if (alive(FIELD(screen, 0x1b4, void *))) return 0; /* a second hero (meeting): not handled yet */
    /* The page shown: 1 attributes ... 3 skills, 4 abilities, 5 biography (see 0x84da20). */
    int page = FIELD(screen, FIELD(screen, 0x4b8, char) ? 0x33c : 0x1bc, int);
    if ((page == 3 || page == 4) && tidy(I, 0)) recalculate(screen, I);
    int point[2];
    point_from_message(point, message);
    int id = 0;
    if (page == 3) id = skill_at((char *)screen + 0x58c, I, point);
    else if (page == 4) id = perk_at((char *)screen + 0x5ac, I, point);
    if (!id || !can_unlearn(I, id)) return 0;

    int cost = price(I);
    int enough = gold(hero_owner(I)) >= cost;
    WString name;
    skill_name(&name, id, hero_level_of(I, id));
    WString *text = format(related_text(screen, enough ? "UnlearnWarning" : "UnlearnNoMoney"), &name, cost);
    if (name.begin) game_free(name.begin);
    WString *header = related_text(screen, "UnlearnHeader");
    if (enough) {
        pending.screen = screen;
        pending.I = I;
        pending.id = id;
        pending.price = cost;
        message_box((char *)screen + 0x184, UNLEARN_DIALOG, 1, 1, header, text, 1);
    } else {
        message_box(0, 0, 0, 0, header, text, 1); /* OK only, nobody to call back */
    }
    return 1;
}

/* "Yes" in the dialog: called by dialog_hook with the screen. */
THISCALL void on_confirm(void *screen, unsigned id) {
    void *I = FIELD(screen, 0x1b0, void *);
    if (id == UNLEARN_DIALOG && pending.screen == screen && pending.I == I && I && *(unsigned *)I == HERO_VTABLE &&
        can_unlearn(I, pending.id)) {
        void *player = hero_owner(I);
        if (player && gold(player) >= pending.price) {
            int cost[7] = {0, 0, 0, 0, 0, 0, pending.price};
            player_spend(player, cost);
            unlearn(screen, I, pending.id);
        }
    }
    pending.screen = 0;
}

/*
 * register_hook: jumped to from the end of the hero screen's message registration (0x8529d2), with the screen in
 * esi. Registers win_left_button_dblclk the way that function registers its messages
 * (0x855940: bool member-function observer), then runs the replaced epilogue.
 */
__asm__(
    ".section .text.hook,\"ax\"\n"
    ".globl entry\n"
    "entry:\n"
    "  .byte 0xe9\n"                /* 0x1383000: jmp register_hook (always rel32) */
    "  .long register_hook - . - 4\n"
    "  .byte 0xe9\n"                /* 0x1383005: jmp dialog_hook */
    "  .long dialog_hook - . - 4\n"
    /* Replaces the start of the screen's dialog callback (0x8e8aa0, thiscall with ecx = screen + 0x184,
       one argument: the dialog id, ret 4). Our id goes to on_confirm, others run the replaced
       instructions (push ecx; mov eax,[esp+8]) and continue at 0x8e8aa5. */
    "dialog_hook:\n"
    "  cmpl $0x4d4d4101, 4(%esp)\n"
    "  jne 1f\n"
    "  sub $0x184, %ecx\n"
    "  jmp on_confirm\n"
    "1:\n"
    "  push %ecx\n"
    "  mov 8(%esp), %eax\n"
    "  jmp 0x8e8aa5\n"
    "register_hook:\n"
    "  add $4, %esp\n"            /* from the replaced code: drop free()'s argument */
    "  push %ebx\n"
    "  sub $12, %esp\n"           /* name buffer {begin, end, capacity} */
    "  push $23\n"
    "  mov $0x5e3e60, %eax\n"     /* allocate (cdecl) */
    "  call *%eax\n"
    "  add $4, %esp\n"
    "  mov %eax, (%esp)\n"
    "  lea 22(%eax), %edx\n"
    "  mov %edx, 4(%esp)\n"
    "  lea 23(%eax), %edx\n"
    "  mov %edx, 8(%esp)\n"
    "  xor %ebx, %ebx\n"
    "1:\n"
    "  mov double_click_name(%ebx), %dl\n"
    "  mov %dl, (%eax,%ebx)\n"
    "  inc %ebx\n"
    "  cmp $23, %ebx\n"
    "  jne 1b\n"
    "  mov %esp, %ebx\n"
    "  push $0\n"                 /* member function pointer {function, adjustment, 0} */
    "  push $0\n"
    "  push $on_double_click\n"
    "  push %ebx\n"
    "  mov %esi, %ecx\n"
    "  mov $0x855940, %eax\n"     /* register, ret 0x10 */
    "  call *%eax\n"
    "  push (%esp)\n"
    "  mov $0x5e40c0, %eax\n"     /* free the name buffer (cdecl) */
    "  call *%eax\n"
    "  add $16, %esp\n"
    "  pop %ebx\n"
    "  pop %esi\n"                /* the rest of the replaced epilogue */
    "  mov %ebp, %esp\n"
    "  pop %ebp\n"
    "  ret\n"
    "double_click_name: .asciz \"win_left_button_dblclk\"\n"
    ".text\n");

/*
 * Code for the .h5mod section that unlearn_anywhere_base.py adds to the base game's H5_Game.exe
 * (Heroes of Might and Magic V without expansions). Built with `unlearn_anywhere_base.py build`:
 * gcc -m32 compiles it freestanding and ld links it to run at 0x1383000, the section's address.
 * Addresses and offsets are documented in docs/exe-patching.md ("Base game").
 *
 * Double-clicking a skill on the hero screen's skills page, or a skill or ability on its
 * abilities page, asks for confirmation when the game's rules allow unlearning it. On "yes" it
 * lowers it by one level (an ability has one level), undoes its one-time effects, recalculates the
 * hero and redraws the pages.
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

/* Virtual functions. `I` is the hero's interface pointer (vtable 0x101aaf4), the hero object is I - 0x1c. */
#define VFN(obj, offset, type) ((type)((*(void ***)(obj))[(offset) / 4]))
#define hero_skills(I, out) VFN(I, 0x168, void(THISCALL *)(void *, IntVec *))(I, out)
#define hero_perks_of(I, skill, out) VFN(I, 0x16c, void(THISCALL *)(void *, int, IntVec *))(I, skill, out)
#define hero_level_of(I, id) VFN(I, 0x15c, int(THISCALL *)(void *, int))(I, id)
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

static int unlearn(void *screen, void *I, int id) {
    if (!can_unlearn(I, id)) return 0;
    find_entry(I, id)->level--; /* at level 0 the entry stays, like a skill never learned */
    undo_effects(I, id);
    void *hero = (char *)I - 0x1c;
    hero_after_learn(hero);
    hero_changed(hero);
    screen_redraw_pages(screen);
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

/* A text of the screen's related-texts table (HeroScreen.(WindowRelatedTexts).xdb), by name. */
static void *related_text(void *screen, const char *name) {
    const char *end = name;
    while (*end) end++;
    struct {
        const char *begin, *end, *capacity;
    } key = {name, end, end};
    char *table = FIELD(screen, 0xa0, char *) + 4;
    table += (*(int **)table)[2];
    return VFN(table, 0x100, void *(THISCALL *)(void *, void *))(table, &key);
}

/* The entry waiting for the player's answer. */
static struct {
    void *screen, *I;
    int id;
} pending;

/* Handler for win_left_button_dblclk, registered on the hero screen. */
THISCALL char on_double_click(void *screen, void *message) {
    void *I = FIELD(screen, 0x1b0, void *);
    if (!I || *(unsigned *)I != HERO_VTABLE) return 0;
    if (alive(FIELD(screen, 0x1b4, void *))) return 0; /* a second hero (meeting): not handled yet */
    /* The page shown: 1 attributes ... 3 skills, 4 abilities, 5 biography (see 0x84da20). */
    int page = FIELD(screen, FIELD(screen, 0x4b8, char) ? 0x33c : 0x1bc, int);
    int point[2];
    point_from_message(point, message);
    int id = 0;
    if (page == 3) id = skill_at((char *)screen + 0x58c, I, point);
    else if (page == 4) id = perk_at((char *)screen + 0x5ac, I, point);
    if (!id || !can_unlearn(I, id)) return 0;
    pending.screen = screen;
    pending.I = I;
    pending.id = id;
    message_box((char *)screen + 0x184, UNLEARN_DIALOG, 1, 1, related_text(screen, "UnlearnHeader"),
                related_text(screen, "UnlearnWarning"), 1);
    return 1;
}

/* "Yes" in the dialog: called by dialog_hook with the screen. */
THISCALL void on_confirm(void *screen, unsigned id) {
    void *I = FIELD(screen, 0x1b0, void *);
    if (id == UNLEARN_DIALOG && pending.screen == screen && pending.I == I && I && *(unsigned *)I == HERO_VTABLE)
        unlearn(screen, I, pending.id);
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

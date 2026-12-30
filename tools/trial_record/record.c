/* GFEJ01, freestanding big-endian PowerPC. No access to the main file handle. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef int i32;
typedef void *ptr;
#define U8(x) (*(u8 *)(x))
#define U16(x) (*(u16 *)(x))
#define U32(x) (*(u32 *)(x))
#define P(x) (*(void **)(x))
#define GAME 0x8032e788
#define ARMY 0x802c8364
#define CMD U8(0x802ed5d0)
#define MAP U8(GAME + 16)
#define REFUNDS U32(0x80004f00)
#define READY U32(0x8000569c)
#define OFF 0x01000000
#define COUNT 64
#define SIZE 8192
#define EXTENT 16384
#define MAGIC 0x46545031
#define MEMCARD ((ptr)0x8031ecc0)
extern ptr alloc(u32), memcpy(ptr, const void *, u32), memset(ptr, int, u32);
extern void release(ptr), rebuild(ptr), place_unit(ptr, int, int), sync_model(ptr);
extern void change_form(ptr), refresh_band(ptr);
extern u32 sally_init(ptr), sally_end(ptr), reader(ptr, ptr);
extern ptr question(const char *), start_menu(ptr, ptr, int);
extern int probe(int, ptr, ptr), mount(int, ptr, int, int), result(int), unmount(int);
extern int open_file(int, const char *, ptr), create_file(int, const char *, int, ptr);
extern int close_file(ptr), read_file(ptr, ptr, int, int), write_file(ptr, ptr, int, int),
    status(int, int, ptr);
extern const volatile u8 edition;
#include "labels.h"

typedef struct {
    u16 iid;
    u8 uses, flags;
} Item;
typedef struct {
    u16 pid;
    Item gear[8];
    u8 skills[16];
} Member;
typedef struct {
    Member member[COUNT];
    Item stock[200];
} Team;
typedef struct {
    u8 index, x, y;
} Place;
typedef struct {
    u8 count;
    Place unit[COUNT];
} Layout;
typedef struct {
    char comment[64];
    u32 magic, sequence, serial, source, baseline, edition, slot, count;
    Team team;
    Layout map[6];
    u8 options[7], individual[COUNT];
} Body;
typedef struct {
    Body body;
    u8 reserve[SIZE - sizeof(Body) - 4];
    u32 crc;
} Page;
_Static_assert(sizeof(Page) == SIZE && sizeof(Member) == 50, "storage");
typedef struct {
    u32 serial, source, slot, baseline, seq, valid;
    int error, step;
    u32 count;
    u8 scene;
    ptr actors[COUNT];
    Layout initial;
    /* The native renderer calls slot 20 at 0x801192e8. */
    u32 vtbl[21];
    u32 *original;
    char filename[20];
    u32 assets, fixed;
    u8 forms[COUNT];
} Context;
Context ctx;
#define S ctx
enum { NONE, RECORDED, RESTORED, FOREIGN, FAILED, BAD };
static u32 checksum(const void *data, u32 size) {
    const u8 *p = data;
    u32 crc = ~0u;
    for (; size--; p++) {
        crc ^= *p;
        for (int j = 0; j < 8; j++)
            crc = (crc >> 1) ^ ((0 - (crc & 1)) & 0xedb88320u);
    }
    return ~crc;
}
static u32 check_page(Page *p) { return checksum((u8 *)p + 64, SIZE - 68); }
static int trial(void) { return READY == 1 && MAP >= 0x5b && MAP <= 0x60 && (U8(GAME + 0x9f) & 8); }
static u16 person(ptr u) { return U16(P(u + 0x188) + 0x18); }
static int list(void) {
    S.count = 0;
    for (ptr u = P(ARMY); u; u = P(u + 0x184)) {
        if (S.count >= COUNT || P(u + 0x190) != (ptr)ARMY || !person(u))
            return 0;
        int i = S.count++;
        while (i && person(S.actors[i - 1]) > person(u)) {
            S.actors[i] = S.actors[i - 1];
            i--;
        }
        if (i && person(S.actors[i - 1]) == person(u))
            return 0;
        S.actors[i] = u;
    }
    return S.count > 0;
}
static int layout(Layout *l) {
    l->count = 0;
    for (ptr u = P(ARMY); u; u = P(u + 0x184)) {
        if (U32(u + 0x1a0) & OFF)
            continue;
        int i = 0;
        while (i < S.count && S.actors[i] != u)
            i++;
        if (i == S.count || l->count >= COUNT)
            return 0;
        l->unit[l->count++] = (Place){i, U8(u + 0x19e), U8(u + 0x19f)};
    }
    return l->count != 0;
}
static int valid_layout(Layout *l) {
    if (!l->count || l->count > S.initial.count)
        return 0;
    for (int i = 0; i < l->count; i++) {
        Place a = l->unit[i];
        if (a.index >= S.count)
            return 0;
        int found = 0;
        for (int j = 0; j < S.initial.count; j++) {
            Place b = S.initial.unit[j];
            if (a.x == b.x && a.y == b.y)
                found = 1;
        }
        if (!found)
            return 0;
        for (int j = 0; j < i; j++) {
            Place b = l->unit[j];
            if (a.index == b.index || (a.x == b.x && a.y == b.y))
                return 0;
        }
    }
    for (int j = 0; j < S.count; j++) {
        if (!(U32(S.actors[j] + 0x1a0) & 0x100))
            continue;
        int found = 0;
        for (int i = 0; i < l->count; i++)
            if (l->unit[i].index == j)
                found++;
        if (!found)
            return 0;
    }
    return 1;
}
enum { CAPTURE, VALIDATE, APPLY };
static int gear(Item *items, ptr live, int count, int op) {
    ptr base = P(0x80364be4);
    for (int i = 0; i < count; i++, items++, live += 8) {
        if (op == CAPTURE) {
            if (!P(live)) {
                *items = (Item){0};
                continue;
            }
            u32 delta = (u32)P(live) - (u32)base;
            if (delta % 72 || delta >= 202 * 72)
                return 0;
            *items = (Item){delta / 72 + 1, U8(live + 4), U8(live + 5)};
        } else if (op == VALIDATE) {
            if (items->iid > (edition == 2 ? 202 : 189) || (items->flags & 63) > 48 ||
                (!items->iid && (items->uses || items->flags)))
                return 0;
        } else {
            P(live) = items->iid ? base + 72 * (items->iid - 1) : 0;
            U8(live + 4) = items->uses;
            U8(live + 5) = items->flags;
            U16(live + 6) = 0;
        }
    }
    return 1;
}
static int transfer(Team *t, int op) {
    for (int i = 0; i < S.count; i++) {
        ptr u = S.actors[i];
        Member *m = t->member + i;
        if (op == CAPTURE) {
            m->pid = person(u);
            memcpy(m->skills, u + 0x1bc, 16);
        } else if (op == VALIDATE) {
            if (m->pid != person(u))
                return 0;
        }
        if (!gear(m->gear, u + 0x1cc, 8, op))
            return 0;
        if (op == APPLY) {
            /* The equipped accessory must be in place before the native
               job swap. It reads the old class skills and updates the gauge. */
            if ((U32(u + 0x1bc) ^ (m->skills[2] << 8)) & 0x200)
                change_form(u);
            else if (U32(u + 0x1bc) & 0x100)
                refresh_band(u);
            memcpy(u + 0x1bc, m->skills, 16);
        }
    }
    return gear(t->stock, (ptr)0x8031e16c, 200, op);
}
/* Only the option bytes written by the native settings screen. 0x9f
 * also contains unrelated flags (notably the Trial Map bit). */
static void options(Body *b, int write) {
    static const u8 offset[] = {0x9c, 0x9d, 0x9e, 0x9f, 0xa0, 0xa4, 0xa5};
    for (int i = 0; i < 7; i++) {
        /* Record-only bits in options[3]: 7 = enemy present, 6 = player
         * present. Bits 2..3 hold player speed here, never in GAME+0x9f.
         * Preserve source options independently for either older format. */
        u8 mask = i == 3 ? (write && !(b->options[i] & 0x80) ? 0x30 : 0x33) : 0xff;
        u8 *v = (u8 *)(GAME + offset[i]);
        if (write)
            *v = (*v & ~mask) | (b->options[i] & mask);
        else
            b->options[i] = (*v & mask) | (i == 3 ? 0x80 : 0);
    }
    u8 *player = (u8 *)(GAME + 0xa7);
    if (!write)
        b->options[3] |= 0x40 | ((*player & 3) << 2);
    else if (b->options[3] & 0x40)
        *player = (*player & ~3) | ((b->options[3] >> 2) & 3);
    for (int i = 0; i < S.count; i++) {
        u32 *flags = S.actors[i] + 0x1a0;
        if (write)
            *flags = (*flags & 0x7fffffff) | ((u32)b->individual[i] << 31);
        else
            b->individual[i] = *flags >> 31;
    }
}
/* Count an equipped skill and its loose scroll as the same asset. Ignore
 * inventory order and equipped flags, keep forge identity and remaining uses.
 * Match non-editable skills by owner. No native learn/refund call on load. */
static u32 value(Item i) {
    if (!i.iid)
        return 0;
    i.flags &= 63;
    return checksum(&i, 4);
}
static int consistent(Team *t, int initial) {
    u32 assets = 0, fixed = 0;
    for (int i = 0; i < 200; i++)
        assets += value(t->stock[i]);
    for (int i = 0; i < S.count; i++) {
        Member *m = t->member + i;
        for (int k = 0; k < 8; k++)
            assets += value(m->gear[k]);
        /* SID 9 belongs to the shifted job. Compare it to the clear's
           form unless an equipped Demi Band / Laguz Band explains the
           transition. All other skill bits still follow normal accounting. */
        int band = 0;
        for (int k = 4; k < 8; k++) {
            Item item = m->gear[k];
            if ((item.flags & 128) && (item.iid == 185 || item.iid == 186))
                band = 1;
        }
        int shifted = (m->skills[2] >> 1) & 1;
        int form = shifted | (band << 1);
        if (initial)
            S.forms[i] = form;
        else if (form != S.forms[i]) {
            ptr u = S.actors[i];
            if ((form ^ S.forms[i]) != 3 || shifted != band ||
                !(U32(u + 0x1bc) & 0x100) || !P(P(u + 0x18c) + 12))
                return 0;
        }
        for (u32 sid = 0; sid < 128; sid++) {
            if (sid == 9 || !(m->skills[(sid >> 3) ^ 3] & (1 << (sid & 7))))
                continue;
            u8 iid = sid < (edition == 2 ? 101 : 97) ? U8(0x80004f10 + sid) : 0;
            if (sid == 73 && edition == 2 && U32(0x80004fdc) == 1)
                iid = 0;
            if (iid)
                assets += value((Item){iid, 1, 0});
            else
                fixed += value((Item){m->pid, sid, 0});
        }
    }
    if (initial) {
        S.assets = assets;
        S.fixed = fixed;
    }
    return fixed == S.fixed && (REFUNDS != 1 || assets == S.assets);
}
static void restore(Body *b) {
    Layout *l = b->map + (MAP - 0x5b);
    transfer(&b->team, APPLY);
    options(b, 1);
    if (l->count) {
        ptr order[COUNT];
        int n = 0;
        for (int i = 0; i < l->count; i++) {
            Place a = l->unit[i];
            ptr u = S.actors[a.index];
            /* Same placement and model commit as native Sally at 0x8011867c. */
            place_unit(u, a.x, a.y);
            if (U32(u + 0x1a0) & OFF)
                U32(u + 0x1a0) &= ~(OFF | 0xfc);
            order[n++] = u;
        }
        for (ptr u = P(ARMY); u; u = P(u + 0x184)) {
            int used = 0;
            for (int i = 0; i < l->count; i++)
                if (order[i] == u)
                    used++;
            if (!used) {
                U32(u + 0x1a0) |= OFF | 0xdc;
                order[n++] = u;
            }
        }
        for (int i = 0; i < n; i++) {
            P(order[i] + 0x180) = i ? order[i - 1] : 0;
            P(order[i] + 0x184) = i + 1 < n ? order[i + 1] : 0;
        }
        P(ARMY) = order[0];
        P(ARMY + 4) = order[n - 1];
        for (int i = 0; i < l->count; i++)
            sync_model(order[i]);
    }
    rebuild((ptr)0x802c8618);
}
static int connect(void) {
    int sector = 0, capacity = 0;
    int r = probe(0, &capacity, &sector);
    if (r || sector != SIZE)
        return -1;
    r = mount(0, MEMCARD, 0, 0);
    if (r < 0)
        return r;
    while ((r = result(0)) == -1) {
    }
    if (r < 0)
        unmount(0);
    return r;
}
enum { QUERY, LOAD, SAVE };
static int transact(int op) {
    int reply = FAILED;
    if (!trial() || !S.valid || MAP != S.scene || !list())
        return BAD;
    ptr raw = alloc(EXTENT + 32);
    if (!raw)
        return FAILED;
    Page *p = (Page *)(((u32)raw + 31) & ~31u);
    u32 file[8], stat[40];
    /* Reject incompatible clears and incomplete snapshots before CARDCreate.
       This includes Full-only item IDs when running Vanilla+. */
    if (op != LOAD) {
        memset(p, 0, SIZE);
        if (!transfer(&p->body.team, CAPTURE) || !transfer(&p->body.team, VALIDATE)) {
            reply = BAD;
            goto done;
        }
    }
    if (op == QUERY) {
        if (!layout(&S.initial)) {
            reply = BAD;
            goto done;
        }
        consistent(&p->body.team, 1);
        S.baseline = checksum(&p->body.team, sizeof(Team)) ^ REFUNDS;
        if (edition == 2)
            S.baseline ^= (U32(0x80003ea8) << 1) | (U32(0x80004fdc) << 2);
    }
    if (op == SAVE) {
        Layout *l = p->body.map;
        if (!layout(l) || !valid_layout(l) || !consistent(&p->body.team, 0)) {
            reply = BAD;
            goto done;
        }
    }
    S.step = 1;
    if ((S.error = connect()) < 0)
        goto done;
    S.step = 2;
    int fresh = 0;
    S.error = open_file(0, S.filename, file);
    if (S.error == -4) {
        if (op == QUERY) {
            reply = NONE;
            goto leave;
        }
        if (op != SAVE || S.seq)
            goto leave;
        S.step = 3;
        S.error = create_file(0, S.filename, EXTENT, file);
        fresh = 1;
    }
    if (S.error < 0)
        goto leave;
    S.step = 4;
    if (file[0] || (S.error = status(0, file[1], stat)) || stat[8] != EXTENT)
        goto close;
    Page *current = 0;
    if (!fresh) {
        S.step = 5;
        if ((S.error = read_file(file, p, EXTENT, 0)))
            goto close;
        for (int j = 0; j < 2; j++) {
            Page *v = p + j;
            if (v->crc != check_page(v))
                continue;
            if (v->body.magic != MAGIC || !v->body.sequence) {
                reply = BAD;
                goto close;
            }
            if (!current || v->body.sequence > current->body.sequence)
                current = v;
        }
        if (!current) {
            reply = BAD;
            goto close;
        }
    }
    Body *b = current ? &current->body : 0;
    int match = b && b->serial == S.serial && b->source == S.source && b->slot == S.slot &&
                b->baseline == S.baseline && b->edition == edition && b->count == S.count;
    if (op == QUERY && b)
        S.seq = b->sequence;
    if ((b && b->sequence != S.seq) || S.seq == ~0u) {
        reply = BAD;
        goto close;
    }
    S.step = 6;
    if (op != SAVE) {
        if (!match) {
            reply = FOREIGN;
            goto close;
        }
        if (!transfer(&b->team, VALIDATE) || b->options[0] >= 0xc0 || !consistent(&b->team, 0) ||
            (b->map[MAP - 0x5b].count && !valid_layout(b->map + MAP - 0x5b))) {
            reply = BAD;
            goto close;
        }
        if (op == LOAD)
            restore(b);
        reply = RESTORED;
    } else {
        Page *next = current == p ? p + 1 : p;
        memset(next, 0, SIZE);
        Body *n = &next->body;
        memcpy(n->comment, "FE9 Rekindled - Trial Maps", 26);
        memcpy(n->comment + 32, S.filename, 16);
        n->magic = MAGIC;
        n->sequence = S.seq + 1;
        n->serial = S.serial;
        n->source = S.source;
        n->baseline = S.baseline;
        n->edition = edition;
        n->slot = S.slot;
        n->count = S.count;
        options(n, 0);
        if (match)
            memcpy(n->map, b->map, sizeof(n->map));
        Layout *l = n->map + (MAP - 0x5b);
        memset(l, 0, sizeof(*l));
        if (!transfer(&n->team, CAPTURE) || !transfer(&n->team, VALIDATE) || !layout(l) ||
            !valid_layout(l) || !consistent(&n->team, 0)) {
            reply = BAD;
            goto close;
        }
        next->crc = check_page(next);
        int offset = (next == p ? 0 : SIZE);
        S.step = 7;
        if ((S.error = write_file(file, next, SIZE, offset)))
            goto close;
        S.step = 8;
        Page *check = next == p ? p + 1 : p;
        if ((S.error = read_file(file, check, SIZE, offset)))
            goto close;
        for (int i = 0; i < SIZE / 4; i++)
            if (((u32 *)check)[i] != ((u32 *)next)[i])
                goto close;
        S.seq++;
        reply = RECORDED;
    }
close:
    if (close_file(file))
        reply = FAILED;
leave:
    if (unmount(0))
        reply = FAILED;
done:
    release(raw);
    return reply;
}

/* Never let the trial action reach the ordinary save branch in BMapSallyProc. */
static int notice;
static int saved_foreign, skipped;
static const char *name(void) {
    switch (notice) {
    case RECORDED:
        if (U8(0x80365440) == 0x87)
            return done_text;
        notice = NONE;
        return label;
    case RESTORED:
        return label;
    case FAILED:
        return failed_text;
    case FOREIGN:
        return other_text;
    case BAD:
        return bad_text;
    default:
        return label;
    }
}
static int available(void) { return U8(0x80365440) == 0x87; }
static void ask(ptr proc, const char *text) {
    CMD = 0x80;
    ptr desc = question(text);
    if (desc) {
        U8(desc + 0x24) = 1;
        ptr m = start_menu(desc, proc, 0);
        if (m && text != load_text && S.seq)
            U8(m + 0x62) = U8(m + 0x63) = 1;
    }
}
static void confirm_save(ptr proc) {
    ask(proc, saved_foreign ? replace_text : (skipped ? reset_text : save_text));
}
static void save(ptr proc) {
    notice = CMD == 0x81 ? transact(SAVE) : NONE;
    if (notice == RECORDED)
        saved_foreign = skipped = 0;
    CMD = 0;
}
static void load(ptr proc) {
    notice = CMD == 0x81 ? transact(LOAD) : NONE;
    skipped = notice != RESTORED;
    CMD = 0;
}
static const u32 save_script[] = {0x200f, (u32)confirm_save, 0x200f, (u32)save, 0x0001100c};
static const u32 load_script[] = {0x200f, (u32)load, 0x0001100c};
static int select_row(ptr obj, ptr menu, ptr row) {
    ptr parent = P(menu + 0x18);
    if (!trial() || !S.valid || U32(parent) != 0x8028a384)
        return 0;
    P(parent + 4) = (ptr)save_script;
    CMD = 0;
    return 5;
}
ptr menu(ptr desc, ptr parent, int arg) {
    if (trial() && S.valid && MAP == S.scene) {
        if (!S.original) {
            S.original = P(0x80365428);
            memcpy(S.vtbl, S.original, sizeof(S.vtbl));
            S.vtbl[3] = (u32)name;
            S.vtbl[8] = (u32)available;
            S.vtbl[11] = (u32)select_row;
        }
        P(0x80365428) = S.vtbl;
    }
    return start_menu(desc, parent, arg);
}
u32 begin(ptr proc) {
    u32 ret = sally_init(proc);
    if (!trial() || !S.valid) {
        S.valid = 0;
        return ret;
    }
    S.scene = MAP;
    S.seq = 0;
    memcpy(S.filename, "FE9TRIAL-R1", 12);
    if (edition == 1)
        S.filename[9] = 'V';
    S.filename[10] = '0' + S.slot;
    notice = transact(QUERY);
    saved_foreign = notice == FOREIGN;
    skipped = 0;
    if (notice == RESTORED) {
        P(proc + 4) = (ptr)load_script;
        ask(proc, load_text);
    }
    return ret;
}
u32 finish(ptr proc) {
    if (S.original) {
        P(0x80365428) = S.original;
        S.original = 0;
    }
    S.valid = 0;
    return sally_end(proc);
}
u32 source(ptr cursor, ptr data) {
    ptr block = data - 0xb8;
    S.valid = 0;
    S.serial = U32(block + 0x48);
    S.source = U32(block + 0x50);
    S.slot = U8(block + 0x62) + 1;
    if (U32(block + 0x40) == 0x4645384a && U32(block + 0x44) == 0x20050201 &&
        U32(block + 0x4c) == 0x4000 && S.serial && S.slot <= 6 && U8(block + 0x64) >= 0x5b &&
        U8(block + 0x64) <= 0x60 && U8(block + 0x65) == 10 &&
        checksum(data - 0x48, 0x4000 - 0x70) == S.source)
        S.valid = 1;
    return reader(cursor, data);
}
const volatile u8 edition = 2;

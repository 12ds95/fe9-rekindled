/* GFEJ01 PowerPC 750. Called on the unrelocated, writable TPL once.
 * No heap allocation, frame callback, mutable globals or retained pointers.
 * Offsets in the program are bytes. Runs stay inside level 0 of one image. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef struct {u32 shape, hash, bytes, command;} Record;
typedef struct {u16 height,width; u32 format,offset;} Image;
typedef struct {u32 magic,count,table; u32 entries[];} Pack;

static inline void apply(u8 *pix, u32 fmt, u32 length, const u8 *src) {
    /* RGB5A3 and RGBA8 use sixteen-entry antialiased text palettes.
     * CMPR uses 4x4 subblocks. IA4 retains per-pixel alpha and intensity. */
    const u32 *colors = (const u32 *)src;
    if (fmt==5 || fmt==6) src+=64;
    u32 stride=fmt==14?8:fmt==6?64:32;
    for (;;) {
        u32 cmd=*(const u32 *)src;
        if (!cmd) return;
        src+=4;
        u32 pos=(cmd>>16)*stride;
        u32 count=cmd&32767;
        if (pos+count*stride>length) return;
        for (u32 i=0;i<count;i++,pos+=stride) {
            u16 *b=(u16 *)(pix+pos);
            if (fmt==5 || fmt==6) {
                for (u32 j=0;j<16;j++) {
                    u32 index=src[j>>1] >> ((1-(j&1))*4) & 15;
                    u32 color=colors[index];
                    if(fmt==6) b[16+j]=color>>16;
                    b[j]=color;
                }
            } else {
                for (u32 k=0;k<stride;k+=4) {
                    *(u32 *)(pix+pos+k)=*(const u32 *)(src+k);
                }
            }
            if (!(cmd&32768) || i+1==count) src+=fmt==2?32:8;
        }
    }
}

__attribute__((section(".entry"))) void translate(Pack *p,const u8 *data) {
    if(p->magic!=0x0020af30 || p->table!=12 || p->count>512) return;
    const Record *first=(const Record *)data;
    for(u32 i=0;i<p->count;i++) {
        u32 offset=p->entries[2*i];
        if(!offset || (offset&3)) continue;
        Image *m=(Image *)((u8 *)p+offset);
        if(m->format>14 || m->width>608 || m->height>448 || !m->offset || m->offset&3) continue;
        u32 shape=m->format<<24|m->height<<12|m->width;
        const Record *r=first;
        while(r->shape && r->shape!=shape) ++r;
        if(!r->shape) continue;
        u8 *pix=(u8 *)p+m->offset;
        u32 hash=17;
        for(u32 t=0;t<r->bytes;t+=4) hash=hash*31+*(u32 *)(pix+t);
        while(r->shape==shape && r->hash!=hash) ++r;
        if(r->shape==shape) apply(pix,m->format,r->bytes,data+r->command);
    }
}

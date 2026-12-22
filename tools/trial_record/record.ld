ENTRY(menu)
SECTIONS {
 . = 0x817c2800;
 .text : { *(.text*) *(.rodata*) *(.data*) *(.sdata*) }
 . = ALIGN(32);
 .bss : { *(.bss*) *(.sbss*) }
 /DISCARD/ : { *(.comment) *(.eh_frame*) }
}
memcpy = 0x800054f4;
memset = 0x8000540c;
alloc = 0x800c2218;
release = 0x800c24c8;
reader = 0x80177f28;
sally_end = 0x8011794c;
sally_init = 0x80117e3c;
start_menu = 0x80023790;
question = 0x801398dc;
rebuild = 0x80021d74;
probe = 0x8021507c;
mount = 0x80215784;
result = 0x802123e8;
unmount = 0x802159c0;
open_file = 0x802166c4;
close_file = 0x802167e0;
create_file = 0x80216b8c;
read_file = 0x80217000;
write_file = 0x8021737c;
status = 0x802177b8;
place_unit = 0x8003745c;
sync_model = 0x8004ff4c;
change_form = 0x8003b140;
refresh_band = 0x8009023c;

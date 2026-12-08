# Code for the .h5mod section added by unlearn_anywhere_base.py to the base game's H5_Game.exe
# (Heroes of Might and Magic V without expansions), assembled at 0x1383000.
#
# register_hook: offset 0. Replaces the end of the hero screen's message registration (0x8529d2),
# and registers the message `hero_unlearn_skill` with the handler `unlearn_last`, the same way the
# function registers `dismiss_hero`.
#
# Keystone can't use labels as absolute addresses, so the file is split into blocks, each starting
# with a line of four `#` and its address, assembled separately; the script places each block at its address.
# The message name, "hero_unlearn_skill" with a terminating zero, is data at 0x1383200.
#### 0x1383000
register_hook:
  add esp, 4                      # from the replaced code: drop free()'s argument
  push ebx
  sub esp, 0xc                    # name buffer {begin, end, capacity}
  push 19                         # strlen("hero_unlearn_skill") + 1
  call 0x5e3e60                   # allocate (cdecl)
  add esp, 4
  mov dword ptr [esp], eax
  lea edx, [eax+18]
  mov dword ptr [esp+4], edx
  lea edx, [eax+19]
  mov dword ptr [esp+8], edx
  xor ebx, ebx
copy:
  mov dl, byte ptr [ebx+0x1383200]
  mov byte ptr [eax+ebx], dl
  inc ebx
  cmp ebx, 19
  jne copy
  mov ebx, esp
  push 0                          # member function pointer {function, adjustment, 0}
  push 0
  push 0x1383080                  # unlearn_last
  push ebx                        # &name
  mov ecx, esi                    # the message map
  call 0x8558d0                   # register a CGMMemFunObserver<CHeroScreen2>, ret 0x10
  push dword ptr [esp]
  call 0x5e40c0                   # free the name buffer (cdecl)
  add esp, 4
  add esp, 0xc
  pop ebx
  pop esi                         # the rest of the replaced epilogue
  mov esp, ebp
  pop ebp
  ret

#### 0x1383080
# unlearn_last: handler for `hero_unlearn_skill`, thiscall with ecx = hero screen (CHeroScreen2) and
# one argument (the message). Lowers the last entry of the hero's skill list that has a level
# above 0 by one level. An entry at level 0 isn't shown and is reused if the id is learned again. Skills and abilities share that list as {level, id} pairs, and an
# ability is always added after its skill, so the last entry never has abilities depending on it.
# Then it undoes the one-time effects the learn function (0xced5e0) applied for that id and runs
# the same recalculation as learning (0xcee930, 0xcb6ba0) and redraws the hero screen's pages.
unlearn_last:
  push ebx
  push esi
  push edi
  push ebp
  mov ebp, ecx
  mov esi, dword ptr [ebp+0x1b0]  # hero, as its CHero interface (vtable 0x101aaf4, object - 0x1c)
  test esi, esi
  je done
  cmp dword ptr [esi], 0x101aaf4
  jne done
  mov eax, dword ptr [esi+0x78]   # skill list begin
  mov ebx, dword ptr [esi+0x7c]   # skill list end
find:
  cmp ebx, eax
  je done
  sub ebx, 8                      # previous entry {level, id}
  cmp dword ptr [ebx], 0
  jle find                        # skip entries at level 0, which the hero screen doesn't show
  mov edi, dword ptr [ebx+4]
  cmp ebx, eax
  jne lower
  cmp dword ptr [ebx], 1          # keep the first skill (normally the faction skill) at level 1
  jle done
lower:
  dec dword ptr [ebx]             # at level 0 the entry stays, like a skill that was never learned
undo:
  lea ecx, [esi-0x1c]             # the hero object, `this` of the learn function's helpers
  cmp edi, 4
  je recalc_4
  cmp edi, 0x80
  je recalc_4
  cmp edi, 5
  je recalc_5
  cmp edi, 0x19
  je recalc_19
  mov eax, 2                      # abilities that raised a primary stat: lower it again
  mov edx, -2
  cmp edi, 0x4f
  je stat
  cmp edi, 0x92
  je stat
  cmp edi, 0x65
  jne not_65
  mov edx, -1
  jmp stat
not_65:
  mov eax, 1
  cmp edi, 0x73
  je stat
  xor eax, eax
  cmp edi, 0x83
  je stat
  mov eax, 3
  cmp edi, 0x51
  je stat
  cmp edi, 0x57
  je stat
  cmp edi, 0x77
  je stat
  cmp edi, 0x7f
  je stat
  jmp recalc
stat:
  push edx                        # amount
  push eax                        # 0, 1, 2 or 3: the stat
  mov ecx, esi
  mov eax, dword ptr [esi]
  call dword ptr [eax+0x1a8]      # add to a primary stat, clamped at 0
  jmp recalc
recalc_4:
  push 0
  call 0xced280
  jmp recalc
recalc_5:
  push 0
  call 0xced150
  jmp recalc
recalc_19:
  call 0xced0c0
  mov dword ptr [esi+0x11c], eax  # hero object + 0x138
recalc:
  lea ecx, [esi-0x1c]
  call 0xcee930
  lea ecx, [esi-0x1c]
  call 0xcb6ba0
  mov ecx, ebp
  call 0x850d90                   # redraw the hero screen's skill and ability pages
done:
  pop ebp
  pop edi
  pop esi
  pop ebx
  ret 4


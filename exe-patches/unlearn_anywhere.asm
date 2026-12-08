# Code for the .h5mod section added by unlearn_anywhere.py, assembled at 0x1305000.
# refresh: offset 0. Wraps the selection-highlight call 0x753910 and swaps jog dial slot 2.
refresh:
  push ebx
  push esi
  push edi
  push ebp
  mov esi, ecx
  push dword ptr [esp+0x14]
  call 0x753910
  sub esi, 0x5d0
  mov eax, dword ptr [esi+0x7dc]
  test eax, eax
  je ok
  cmp eax, 4
  jne done
ok:
  cmp dword ptr [esi+0x7e4], 0
  je deselect
  push 0xf669ec
  push 0xf669d0
  call setbtn
  mov dl, 1
  jmp enable
deselect:
  push 0xf66980
  push 0xf66a34
  call setbtn
  xor dl, dl
  mov ecx, dword ptr [esi+0x1b4]
  test ecx, ecx
  je c1
  mov eax, dword ptr [ecx+4]
  mov eax, dword ptr [eax+4]
  cmp dword ptr [eax+ecx+8], 0
  jge enable
c1:
  mov ecx, dword ptr [esi+0x1a4]
  mov eax, dword ptr [ecx]
  call dword ptr [eax+0x74]
  push dword ptr [esi+0x1b0]
  mov ecx, eax
  mov edx, dword ptr [eax]
  call dword ptr [edx+0x3c]
  test al, al
  mov dl, 0
  je enable
  cmp dword ptr [esi+0x7dc], 1
  je enable
  cmp byte ptr [esi+0x760], 0
  je enable
  mov dl, 1
enable:
  movzx edx, dl
  mov ecx, dword ptr [esi+0x73c]
  mov eax, dword ptr [ecx]
  push edx
  push 2
  call dword ptr [eax+8]
done:
  pop ebp
  pop edi
  pop esi
  pop ebx
  ret 4
setbtn:
  sub esp, 0x30
  push dword ptr [esp+0x34]
  lea ecx, [esp+4]
  call 0x4dc940
  push dword ptr [esp+0x38]
  lea ecx, [esp+0x10]
  call 0x4dc940
  mov ecx, dword ptr [esi+0xa0]
  mov eax, dword ptr [ecx+4]
  lea ecx, [ecx+4]
  add ecx, dword ptr [eax+8]
  mov eax, dword ptr [ecx]
  lea edx, [esp]
  push edx
  call dword ptr [eax+0x10c]
  mov edi, eax
  lea ecx, [esp+0xc]
  call 0x5c1d00
  mov dword ptr [esp+0x18], eax
  test eax, eax
  je n1
  inc dword ptr [eax+8]
n1:
  mov byte ptr [esp+0x1c], 0
  push edi
  lea ecx, [esp+0x24]
  call 0x4dc9b0
  mov dword ptr [esp+0x2c], 0
  push dword ptr [esp+0xc]
  call 0x4dd510
  add esp, 4
  push dword ptr [esp]
  call 0x4dd510
  add esp, 4
  mov ecx, dword ptr [esi+0x73c]
  mov eax, dword ptr [ecx]
  lea edx, [esp+0x18]
  push edx
  push 2
  call dword ptr [eax+4]
  add esp, 0x30
  ret 8
# confirm_tail: offset 330 (0x14a). Replaces the end of the unlearn confirm step (0x75d78f-0x75d79b),
# which sends NWorld::CUnlearnHeroSkillCmd. The confirm step clears the selection (+0x7e4) without
# going through the selection-highlight call, so the jog dial would keep the unlearn icon while the
# button already means "dismiss hero". After sending the command as before, this runs `refresh`
# with no selection, which puts the dismiss-hero button back.
confirm_tail:
  mov ecx, dword ptr [esi+0x1a8]
  push edx
  mov eax, dword ptr [ecx]
  call dword ptr [eax]
  lea ecx, [esi+0x5d0]
  push 0
  call refresh
  pop esi
  ret

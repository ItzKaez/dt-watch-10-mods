"""
Reveil : appui long (>= 1,5 s puis relacher) sur l'ecran = arret complet. Le bouton lateral marche toujours.
Un toucher bref ou un glissement ne fait plus rien (le geste retour 0x54 est ignore aussi).

AlarmRemindScreen::onTouchEvent (vtable 0x1025330c +0x1c = 0x100874cc, propre a cet ecran) recoit
(this, x, y, type) ; types : 2 = appui, 1 = relache, 3 = glisse, 0x54 = geste retour.
Code dans la cave 0x100abc84 (handlers de test du shell Zephyr, inutilises) ; 0x100874cc saute dedans.
Horloge ms : 0x101f5504. Heure de l'appui en RAM libre 0x2ff68f8c. finish = 0x101f1b96 (comme le bouton).
Le reveil n'a pas de rappel : une fois ferme il ne resonne pas avant sa prochaine occurrence.
"""
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB
B = 0x10000000
START, END = 0x100874cc, 0x100874e8
ORIG = bytes.fromhex('064a08b51188994205d100231a466af16ffb002008bd0220fce700bf')
CAVE, CAVE_END = 0x100abc84, 0x100abda8
CAVE_HEAD = bytes.fromhex('022908b5')
HOLD_MS = 1500
ASM = f"""
    cmp r3, #2
    bne up
    push {{r3, lr}}
    bl 0x101f5504
    movw r1, #0x8f8c
    movt r1, #0x2ff6
    str r0, [r1]
    movs r0, #0
    pop {{r3, pc}}
up:
    cmp r3, #1
    bne ign
    push {{r4, lr}}
    mov r4, r0
    bl 0x101f5504
    movw r1, #0x8f8c
    movt r1, #0x2ff6
    ldr r2, [r1]
    movs r3, #0
    str r3, [r1]
    cbz r2, done
    subs r0, r0, r2
    movw r3, #{HOLD_MS}
    cmp r0, r3
    blo done
    mov r0, r4
    bl 0x101f1b96
done:
    movs r0, #0
    pop {{r4, pc}}
ign:
    movs r0, #0
    bx lr
"""
def apply(a):
    ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
    o = START - B
    assert bytes(a[o:o + len(ORIG)]) == ORIG
    c = CAVE - B
    assert bytes(a[c:c + 4]) == CAVE_HEAD
    code = bytes(ks.asm(ASM, CAVE)[0])
    assert len(code) <= CAVE_END - CAVE
    a[c:c + len(code)] = code
    j = bytes(ks.asm(f'b.w {CAVE:#x}', START)[0])
    j += b'\x00\xbf' * ((END - START - len(j)) // 2)
    a[o:o + len(j)] = j
    return [(o, o + len(j)), (c, c + len(code))]

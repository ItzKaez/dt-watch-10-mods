"""
Appels : pouvoir quitter l'ecran d'appel en cours pour utiliser la montre (glisser vers la droite = retour).

Pendant un appel, la montre affiche PhoneScreen (vtable 0x1024f0ac). Son onTouchEvent (slot +0x1c,
0x1006fabc, args this, x, y, type) ne gere que appui (2), glisse (3) et relache (1) pour faire defiler
ses boutons ; le geste retour (type 0x54) renvoie 2 et n'a aucun effet, et le bouton lateral ne fait
qu'eteindre l'ecran : on reste bloque sur l'appel. IncomingCallScreen (sonnerie), lui, fait deja
"retour" sur 0x54 via 0x101f1bbc(this, x, 0, 0).

Patch : on remplace l'appel de journal au debut de PhoneScreen::onTouchEvent (0x1006fac2..0x1006fae8)
par le meme traitement : si type == 0x54 -> 0x101f1bbc(this, x, 0, 0) et on renvoie 0. L'appel continue
sur le telephone. Quand l'appel change d'etat (evenement 0xf3), le systeme rouvre PhoneScreen comme avant,
et a la fin de l'appel il ferme PhoneScreen par son nom (sans effet si on l'a deja quitte).
"""
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB
B = 0x10000000
START, END = 0x1006fac2, 0x1006fae8
ORIG = bytes.fromhex('036886b01b6988461646044698470025cde900082a4b40f265320320cde90267284962f1b0fc')
ASM = """
    sub sp, #0x18
    mov r8, r1
    mov r6, r2
    mov r4, r0
    movs r5, #0
    cmp r7, #0x54
    bne suite
    mov r1, r8
    movs r2, #0
    movs r3, #0
    bl 0x101f1bbc
    b 0x1006fb18
suite:
"""

def apply(a):
    ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
    o = START - B
    assert bytes(a[o:o + len(ORIG)]) == ORIG, bytes(a[o:o + len(ORIG)]).hex()
    code = bytes(ks.asm(ASM, START)[0])
    n = END - START
    assert len(code) <= n, len(code)
    code += bytes.fromhex('00bf') * ((n - len(code)) // 2)
    a[o:o + n] = code
    return [(o, o + n)]

"""
v3 - Reveil progressif pilote directement par l'ecran du reveil (AlarmRemindScreen).

Constat (desassemblage) : l'ecran du reveil a un minuteur de 200 ms (0x101e2d28).
  - toutes les 7 ticks (1,4 s) il arrete puis relance la sonnerie de type 1 (musique +
    serie de vibrations), ce qui remet la vibration a zero en permanence : d'ou une
    intensite constante, impossible a faire monter ;
  - au-dela de 30 000 ms (0x752f) il ferme l'ecran : d'ou les 30 s.

Patch :
  1. 0x101e2d34 : seuil de fermeture 0x752f -> 0x16000 (~90 s).
  2. 0x101e2d4a-0x101e2d7b : au lieu de relancer la sonnerie, on pilote le moteur a chaque tick
     (t = numero de tick de 200 ms, compte dans [this+0xec]) :
        - cycle de 8 ticks (1,6 s) ; le moteur est en marche pendant les (t>>5)+1 premiers ticks
          -> 0,2 s de vibration toutes les 1,6 s au debut, puis de plus en plus long,
             vibration continue a partir de ~45 s ;
        - intensite PWM = min(255, t + 64) -> ~25 % au debut, 100 % vers 38 s.
     Le moteur est coupe par l'arret de sonnerie deja appele a la fermeture de l'ecran
     (onDestroy -> 0x100ef1b0 -> 0x100f121c).
Aucune musique n'est plus lancee par l'ecran du reveil.
"""
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

THR_ADDR = 0x101e2d34
THR_ORIG = bytes.fromhex('47f22f52')   # movw r2, #0x752f  (verifie par le build)
BLK_START, BLK_END = 0x101e2d4a, 0x101e2d7c   # 0x101e2d7c : bl 0x100dae18 (repaint, garde)
PWM_HANDLE_PTR = 0x38125bb0
PWM_SET = 0x101f5a74

def assemble_threshold():
    ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
    return bytes(ks.asm('mov.w r2, #0x16000', THR_ADDR)[0])

def assemble_mov_r1_90s():
    ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
    return bytes(ks.asm('mov.w r1, #0x16000', 0x100895ca)[0])

# Petite fonction "pwm(r1 = intensite)" logee a la place du journal de onCreate
# (0x100895b2-0x100895c3) ; onCreate saute par-dessus.
HELP_START, HELP_END = 0x100895b2, 0x100895c4
HELP_ORIG = bytes.fromhex('0f4940f2cf120e4bcde90001032048f142ff')
HELPER = HELP_START + 2
def assemble_helper():
    ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
    code = bytes(ks.asm(f'b {HELP_END:#x}', HELP_START)[0])
    code += bytes(ks.asm(f'movw r0, #0x5bb0; movt r0, #0x3812; ldr r0, [r0]; b.w {PWM_SET:#x}', HELPER)[0])
    assert len(code) <= HELP_END - HELP_START, len(code)
    return code + bytes([0x00, 0xbf]) * ((HELP_END - HELP_START - len(code)) // 2)

# v8 : intensite = sat8(2t - 45) : 0 les 4,5 premieres s, 100 % a t=150 (30 s)
#      t < 150 : marche si (t & 7) <= min(t >> 4, 3)  (pulsations qui s'allongent)
#      t >= 150 (phase max) : marche si ((t*t ^ t) >> 3) & 7 <= 3 -> pulsations irregulieres
ASM = """
    ldr.w  r2, [r4, #0xec]
    adds   r3, r2, #1
    str.w  r3, [r4, #0xec]
    adds   r1, r2, r2
    subs   r1, #45
    usat   r1, #8, r1
    mov    r0, r2
    cmp    r2, #150
    ittt   hs
    mulhs  r0, r0, r0
    eorhs  r0, r2
    lsrhs  r0, r0, #3
    and    r0, r0, #7
    usat   r3, #2, r2, asr #4
    cmp    r0, r3
    it     hi
    movhi  r1, #0
    bl     {HELP:#x}
    mov    r0, r4
"""

def assemble_block():
    ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
    code = bytes(ks.asm(ASM.format(HELP=HELPER), BLK_START)[0])
    assert len(code) <= BLK_END - BLK_START, f'trop long {len(code)}'
    return code + bytes([0x00, 0xbf]) * ((BLK_END - BLK_START - len(code)) // 2)

# onPause : le journal (0x10089632-0x10089641) est remplace par "rallumer l'ecran"
# (backlight = 0x100ddf3c() ; turnonBacklight(backlight, 1) = 0x100de070), pour que
# l'ecran du reveil ne s'eteigne pas.
PAUSE_START, PAUSE_END = 0x10089632, 0x10089644
PAUSE_ORIG = bytes.fromhex('074940f20f22cde90001054b032048f102ff')
def assemble_pause():
    ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
    c = bytes(ks.asm('bl 0x100ddf3c; movs r1, #1; bl 0x100de070', PAUSE_START)[0])
    return c + bytes([0x00, 0xbf]) * ((PAUSE_END - PAUSE_START - len(c)) // 2)

if __name__ == '__main__':
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB); md.skipdata = True
    t = assemble_threshold()
    for i in md.disasm(t, THR_ADDR): print(f'{i.address:08x}: {i.mnemonic:7s} {i.op_str}')
    b = assemble_block()
    for i in md.disasm(b, BLK_START): print(f'{i.address:08x}: {i.mnemonic:7s} {i.op_str}')
    print(len(b), 'octets')

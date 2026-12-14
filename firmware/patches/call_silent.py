"""
Appels : vibration seule, plus de sonnerie jouee par la montre.

A un appel entrant (btcall_bt_event_proc, BT_HFP_CALL_INCOMING 0x100557cc) la montre :
  - lance la vibration en boucle (0x10040f52 -> 0x100f13d0) si le mode de rappel d'appel != 0 ;
  - et, si ce mode vaut 2, joue /SD:A/callring.act en boucle (0x10055846 -> 0x100f6108).
On remplace le nom du fichier joue/arrete par /1:/ring/drain.mp3 (MP3 silencieux de 3 s deja
utilise par le reveil) dans les 4 litteraux qui le referencent : la vibration est inchangee,
la lecture et son arret restent coherents (meme nom).
"""
import struct
B = 0x10000000
CALLRING, SILENT = 0x102701b1, 0x1029359a
LITS = [0x10055560, 0x100558fc, 0x10055a80, 0x100ef408]

def apply(a):
    out = []
    for l in LITS:
        o = l - B
        assert struct.unpack_from('<I', a, o)[0] == CALLRING, hex(l)
        struct.pack_into('<I', a, o, SILENT)
        out.append((o, o + 4))
    return out

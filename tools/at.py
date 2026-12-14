"""Envoie des commandes AT a la montre : python at.py COM4 <attente_s> "AT+..." ..."""
import serial,sys,time
s=serial.Serial(sys.argv[1],2000000,timeout=0.5)
for c in sys.argv[3:]:
    s.write((c+'\r\n').encode()); time.sleep(float(sys.argv[2]))
    try: print(c,'->',s.read(4096))
    except Exception as e: print(c,'-> (port ferme)',e); break

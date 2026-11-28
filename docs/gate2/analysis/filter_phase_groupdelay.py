import numpy as np, scipy.signal as s
f=np.array([8,9,10,11,12.0])
for fs in (500,1000):
  print(f"--- fs={fs} Hz   (phase response deg | group delay ms) at {f.tolist()} Hz")
  for band,N in [((8,12),1),((8,12),2),((8,12),4),((6,14),2),((4,16),2)]:
    sos=s.butter(N,band,btype='band',fs=fs,output='sos')
    fd=np.linspace(7,13,6001); _,h=s.sosfreqz(sos,worN=fd,fs=fs)
    ph=np.unwrap(np.angle(h)); gd=-np.gradient(ph,2*np.pi*fd)*1e3
    pi=np.interp(f,fd,np.degrees(ph)); gi=np.interp(f,fd,gd)
    print(f"butter {band} N={N}: phase "+" ".join(f"{p:+6.0f}" for p in pi)+" | GD "+" ".join(f"{g:5.0f}" for g in gi))

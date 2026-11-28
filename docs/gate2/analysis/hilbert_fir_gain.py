import numpy as np, scipy.signal as s
for fs_ar in (125,250,500):
  for N in (5,10,20):
    ntap=2*N+1
    # type III Hilbert via windowed ideal (Hamming)
    n=np.arange(-N,N+1); h=np.where(n%2!=0, 2/(np.pi*np.where(n==0,1,n)),0.0)*np.hamming(ntap)
    w,H=s.freqz(h,worN=[8,10,12],fs=fs_ar)
    print(f"fs_ar={fs_ar:3d} taps={ntap:2d} lookahead={N/fs_ar*1e3:5.0f} ms |H|@8/10/12 = "+" ".join(f"{abs(x):.3f}" for x in H))

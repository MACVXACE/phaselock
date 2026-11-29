| method | chosen point | edge dims | dev median | dev mean +- SD | yield | wrong-half |
|---|---|---|---|---|---|---|
| Burg-AR | {'order': 50, 'context_s': 1.0, 'half_bw': 3.0} | order,context_s,half_bw | 27.3 | 28.5 +- 8.6 | 0.30 | 0.065 |
| ecHT | {'half_bw': 3.0, 'filt_order': 1, 'window_s': 0.5} | half_bw,filt_order,window_s | 28.6 | 31.0 +- 9.1 | 0.31 | 0.074 |
| c-ecHT | {'half_bw': 5.0, 'filt_order': 2, 'window_s': 0.125} | half_bw,filt_order,window_s | 27.9 | 29.4 +- 8.1 | 0.34 | 0.064 |
| phastimate-AR | {'window': 1000, 'ar_order': 50} | window,ar_order | 30.9 | 32.8 +- 9.1 | 0.29 | 0.079 |
| Fourier | {'window_s': 0.25} | window_s | 37.0 | 38.4 +- 11.8 | 0.19 | 0.112 |
| ETP | {'window_s': 0.5} | - | 44.6 | 43.8 +- 11.4 | 0.30 | 0.138 |
| PHASELOCK | {'L': 16, 'P': 9, 'D': 2, 'half_bw': 2.0} | L,P,D,half_bw | 30.3 | 33.3 +- 10.2 | 0.27 | 0.084 |
| PHASELOCK-kernel-default | {'L': 8, 'P': 7, 'D': 2, 'half_bw': 5.0} | - | 33.8 | 36.1 +- 10.3 | 0.20 | 0.092 |

PHASELOCK vs c-ecHT (dev, descriptive): mean diff -3.85 deg, SD(diff) 3.22, HL -3.51, one-sided p 1.000, 97.5% LCB -4.75, UCB -2.46; MDE(n=40, alpha=0.025, power=0.8) = 1.46 deg (SESOI 5 deg)
PHASELOCK kernel default (P=7, +-5 Hz, descriptive, outside grid): mean 36.1 +- 10.3, median 33.8 vs grid-best mean 33.3 +- 10.2, median 30.3

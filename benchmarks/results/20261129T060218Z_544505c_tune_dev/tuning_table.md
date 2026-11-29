| method | chosen point | edge dims | dev median | dev mean +- SD | yield | wrong-half |
|---|---|---|---|---|---|---|
| Burg-AR | {'order': 30, 'context_s': 1.0, 'half_bw': 2.0} | order,context_s,half_bw | 32.0 | 32.8 +- 9.2 | 0.34 | 0.081 |
| ecHT | {'half_bw': 3.0, 'filt_order': 1, 'window_s': 0.5} | half_bw,filt_order,window_s | 28.6 | 31.0 +- 9.1 | 0.31 | 0.074 |
| c-ecHT | {'half_bw': 3.0, 'filt_order': 1, 'window_s': 0.5} | half_bw,filt_order,window_s | 29.6 | 31.0 +- 9.0 | 0.31 | 0.072 |
| phastimate-AR | {'window': 500, 'ar_order': 30} | window,ar_order | 32.8 | 33.7 +- 9.2 | 0.29 | 0.083 |
| Fourier | {'window_s': 0.5} | window_s | 45.6 | 46.1 +- 11.1 | 0.24 | 0.134 |
| ETP | {'window_s': 0.5} | - | 44.6 | 43.8 +- 11.4 | 0.30 | 0.138 |
| PHASELOCK | {'L': 16, 'P': 9, 'D': 2, 'half_bw': 2.0} | L,P,D,half_bw | 30.6 | 33.3 +- 9.9 | 0.27 | 0.085 |
| PHASELOCK-kernel-default | {'L': 8, 'P': 7, 'D': 2, 'half_bw': 5.0} | - | 33.7 | 36.1 +- 10.4 | 0.20 | 0.091 |

PHASELOCK vs c-ecHT (dev, descriptive): mean diff -2.29 deg, SD(diff) 2.14, HL -2.42, one-sided p 1.000, 97.5% LCB -3.31, UCB -1.29; MDE(n=40, alpha=0.025, power=0.8) = 0.97 deg (SESOI 5 deg)
PHASELOCK kernel default (P=7, +-5 Hz, descriptive, outside grid): mean 36.1 +- 10.4, median 33.7 vs grid-best mean 33.3 +- 9.9, median 30.6

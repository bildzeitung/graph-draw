
## study (19 graphs): regret against the best setting per graph

| setting | crossings | stress | q_rng | q_knn | community | balanced | time |
|---|---:|---:|---:|---:|---:|---:|---:|
| defaults | 1.22 | 1.54 | 1.01 | 1.01 | 1.00 | 1.17 | 1.00x |
| sgd15 | 2.54 | 1.00 | 3.08 | 1.89 | 1.97 | 2.01 | 4.44x |
| sgd15_eta4 | 2.25 | 1.03 | 3.19 | 1.91 | 1.95 | 1.98 | 4.56x |
| sgd15_eta1 | 3.14 | 1.05 | 3.05 | 1.94 | 1.87 | 2.14 | 4.39x |

crossings per graph

| graph | defaults | sgd15 | sgd15_eta4 | sgd15_eta1 |
|---|---:|---:|---:|---:|
| ba_tree_1000 | 26 | 1817 | 1480 | 1287 |
| binary_tree_1023 | 141.3 | 897 | 777.3 | 817 |
| caterpillar_500 | 0 | 0 | 0 | 0 |
| grid30_pendants | 0 | 2 | 0 | 0.3333 |
| grid50_edges_removed_30 | 7.333 | 96.67 | 84.67 | 85 |
| hexagon_294 | 0 | 0 | 0 | 0 |
| lfr_0.06 | 7.919e+05 | 9.227e+05 | 9.237e+05 | 9.705e+05 |
| lfr_0.1 | 1.056e+06 | 1.269e+06 | 1.253e+06 | 1.291e+06 |
| lfr_0.2 | 2.163e+06 | 2.429e+06 | 2.427e+06 | 2.416e+06 |
| lfr_1000 | 7.919e+05 | 9.227e+05 | 9.237e+05 | 9.705e+05 |
| noack_0.4 | 1.287e+08 | 1.4e+08 | 1.4e+08 | 1.373e+08 |
| noack_0.5 | 1.969e+08 | 2.189e+08 | 2.189e+08 | 2.112e+08 |
| powerlaw_1000 | 8.67e+04 | 9.537e+04 | 9.205e+04 | 9.332e+04 |
| random_tree_1000 | 4.667 | 37 | 20 | 20 |
| rnd_grid_032 | 0 | 0 | 0 | 0 |
| sierpinski_06 | 19.33 | 0 | 0 | 1 |
| spider_a | 1.101e+04 | 4908 | 4811 | 4828 |
| star_100 | 0 | 0 | 0 | 0 |
| tree_06_04 | 78 | 1.564e+04 | 1.458e+04 | 1.265e+04 |

stress per graph

| graph | defaults | sgd15 | sgd15_eta4 | sgd15_eta1 |
|---|---:|---:|---:|---:|
| ba_tree_1000 | 0.2383 | 0.08087 | 0.081 | 0.081 |
| binary_tree_1023 | 0.169 | 0.115 | 0.1196 | 0.1216 |
| caterpillar_500 | 0.02907 | 0.008533 | 0.0093 | 0.009833 |
| grid30_pendants | 0.0197 | 0.0139 | 0.0139 | 0.0139 |
| grid50_edges_removed_30 | 0.01377 | 0.0068 | 0.0068 | 0.006833 |
| hexagon_294 | 0.008667 | 0.004 | 0.004 | 0.004033 |
| lfr_0.06 | 0.193 | 0.1599 | 0.1593 | 0.1606 |
| lfr_0.1 | 0.1904 | 0.1657 | 0.1642 | 0.1649 |
| lfr_0.2 | 0.2043 | 0.1791 | 0.1792 | 0.1787 |
| lfr_1000 | 0.193 | 0.1599 | 0.1593 | 0.1606 |
| noack_0.4 | 0.252 | 0.2367 | 0.2367 | 0.2345 |
| noack_0.5 | 0.2432 | 0.2377 | 0.2377 | 0.2345 |
| powerlaw_1000 | 0.1936 | 0.1499 | 0.1486 | 0.1505 |
| random_tree_1000 | 0.05787 | 0.03327 | 0.0349 | 0.03827 |
| rnd_grid_032 | 0.0165 | 0.0111 | 0.0111 | 0.0111 |
| sierpinski_06 | 0.02 | 0.0123 | 0.0123 | 0.01263 |
| spider_a | 0.1144 | 0.0294 | 0.04053 | 0.0472 |
| star_100 | 0.1791 | 0.1699 | 0.1699 | 0.1698 |
| tree_06_04 | 0.1713 | 0.1427 | 0.1426 | 0.1426 |

## anvaka (53 graphs): regret against the best setting per graph

| setting | crossings | stress | q_rng | q_knn | community | balanced | time |
|---|---:|---:|---:|---:|---:|---:|---:|
| defaults | 1.13 | 1.64 | 1.03 | 1.01 | 1.05 | 1.18 | 1.00x |
| sgd15 | 1.89 | 1.00 | 3.75 | 2.04 | 1.03 | 1.91 | 2.78x |
| sgd15_eta4 | 1.86 | 1.06 | 3.83 | 2.07 | 1.04 | 1.95 | 2.77x |
| sgd15_eta1 | 1.85 | 1.09 | 3.81 | 2.12 | 1.07 | 1.97 | 2.73x |

crossings per graph

| graph | defaults | sgd15 | sgd15_eta4 | sgd15_eta1 |
|---|---:|---:|---:|---:|
| anvaka/bench_ba500 | 2.151e+04 | 2.268e+04 | 2.152e+04 | 2.156e+04 |
| anvaka/bench_binTree8 | 59.33 | 231 | 185.3 | 207.3 |
| anvaka/bench_caterpillars | 0 | 0 | 0 | 0 |
| anvaka/bench_cliqueCircle | 429 | 617.3 | 622.3 | 610.7 |
| anvaka/bench_communities | 3.883e+04 | 3.586e+04 | 3.499e+04 | 3.504e+04 |
| anvaka/bench_er1000 | 2.839e+05 | 2.442e+05 | 2.378e+05 | 2.461e+05 |
| anvaka/bench_forest5k | 779 | 1015 | 1062 | 1158 |
| anvaka/bench_grid20 | 0 | 0 | 0 | 0 |
| anvaka/bench_gridIsolates | 0 | 0 | 0 | 0 |
| anvaka/bench_java | 1.363e+06 | 2.117e+06 | 1.994e+06 | 1.984e+06 |
| anvaka/bench_paTree3k | 334 | 1.872e+04 | 1.593e+04 | 1.582e+04 |
| anvaka/bench_protein | 6.747e+04 | 6.889e+04 | 6.947e+04 | 6.926e+04 |
| anvaka/bench_rgg1500 | 8.951e+04 | 9.12e+04 | 9.112e+04 | 9.108e+04 |
| anvaka/bench_sbm8x50 | 4.282e+04 | 3.784e+04 | 3.944e+04 | 3.894e+04 |
| anvaka/bench_sciMet | 1.554e+06 | 1.734e+06 | 1.73e+06 | 1.736e+06 |
| anvaka/bench_yeast | 7.027e+05 | 8.373e+05 | 8.128e+05 | 8.319e+05 |
| anvaka/countries | 57.33 | 102.3 | 106 | 112 |
| anvaka/gen_binary | 352 | 3379 | 2986 | 3229 |
| anvaka/gen_groups8x250 | 2.774e+05 | 2.801e+05 | 2.794e+05 | 2.961e+05 |
| anvaka/gen_pieces300 | 266 | 378.7 | 442.3 | 480.3 |
| anvaka/languages | 107.3 | 3619 | 3132 | 2975 |
| anvaka/london_underground | 19.67 | 18.67 | 19.33 | 21.67 |
| anvaka/miserables | 790.3 | 993.3 | 961.3 | 968.7 |
| anvaka/ss_08blocks | 6 | 101.7 | 101.7 | 64.67 |
| anvaka/ss_1138_bus | 626.7 | 1183 | 1230 | 1352 |
| anvaka/ss_CSphd | 60.33 | 474 | 428.3 | 395.7 |
| anvaka/ss_G11 | 746.7 | 663 | 680.3 | 706.7 |
| anvaka/ss_G43 | 6.426e+06 | 6.406e+06 | 6.274e+06 | 6.062e+06 |
| anvaka/ss_Harvard500 | 3.904e+04 | 5.905e+04 | 5.89e+04 | 5.93e+04 |
| anvaka/ss_NotreDame_yeast | 9765 | 1.791e+04 | 1.762e+04 | 1.817e+04 |
| anvaka/ss_SmallW | 1.969e+04 | 2.991e+04 | 2.88e+04 | 2.473e+04 |
| anvaka/ss_USAir97 | 1.486e+05 | 1.594e+05 | 1.654e+05 | 1.657e+05 |
| anvaka/ss_bcsstk02 | 5.459e+05 | 5.492e+05 | 5.463e+05 | 5.492e+05 |
| anvaka/ss_blckhole | 7317 | 7815 | 7711 | 7725 |
| anvaka/ss_cis_n4c6_b15 | 195.3 | 3674 | 3526 | 3505 |
| anvaka/ss_dw256A | 845.3 | 645.7 | 718.7 | 860.3 |
| anvaka/ss_dwt_419 | 2197 | 2456 | 2415 | 2392 |
| anvaka/ss_dwt_512 | 1134 | 1169 | 1156 | 1136 |
| anvaka/ss_fs_541_1 | 1.925e+04 | 1.817e+05 | 1.817e+05 | 1.235e+05 |
| anvaka/ss_gams30a | 3968 | 8751 | 7987 | 7166 |
| anvaka/ss_lp_share2b | 7262 | 7897 | 8037 | 8519 |
| anvaka/ss_lp_ship12s | 5.899e+05 | 9.564e+05 | 9.548e+05 | 9.521e+05 |
| anvaka/ss_lshp1882 | 95.67 | 0 | 0 | 0 |
| anvaka/ss_olm1000 | 183.3 | 75.67 | 85.33 | 107.3 |
| anvaka/ss_oscil_dcop_01 | 108.7 | 192.7 | 158 | 172.7 |
| anvaka/ss_plat1919 | 6.838e+04 | 6.535e+04 | 6.653e+04 | 6.84e+04 |
| anvaka/ss_qh882 | 950 | 1874 | 1856 | 1695 |
| anvaka/ss_rajat14 | 7113 | 1.665e+04 | 1.535e+04 | 1.223e+04 |
| anvaka/ss_sphere3 | 772.3 | 700.7 | 760 | 774.7 |
| anvaka/ss_tols2000 | 2.247e+05 | 2.277e+05 | 2.277e+05 | 2.278e+05 |
| anvaka/ss_west0497 | 3.094e+04 | 3.585e+04 | 3.582e+04 | 3.589e+04 |
| anvaka/wordnet_mammals | 41.67 | 1744 | 1495 | 1418 |
| anvaka/world_metros | 50.67 | 77.33 | 63.67 | 67.33 |

stress per graph

| graph | defaults | sgd15 | sgd15_eta4 | sgd15_eta1 |
|---|---:|---:|---:|---:|
| anvaka/bench_ba500 | 0.1862 | 0.1442 | 0.142 | 0.1453 |
| anvaka/bench_binTree8 | 0.1615 | 0.1078 | 0.1142 | 0.1163 |
| anvaka/bench_caterpillars | 0.07823 | 0.02517 | 0.02557 | 0.02637 |
| anvaka/bench_cliqueCircle | 0.0741 | 0.02137 | 0.0211 | 0.02117 |
| anvaka/bench_communities | 0.1619 | 0.1422 | 0.1416 | 0.1417 |
| anvaka/bench_er1000 | 0.2038 | 0.1769 | 0.1775 | 0.1794 |
| anvaka/bench_forest5k | 0.166 | 0.1086 | 0.1115 | 0.1178 |
| anvaka/bench_grid20 | 0.0155 | 0.0131 | 0.0131 | 0.0131 |
| anvaka/bench_gridIsolates | 0.01497 | 0.0122 | 0.0122 | 0.01227 |
| anvaka/bench_java | 0.1688 | 0.1224 | 0.1212 | 0.1216 |
| anvaka/bench_paTree3k | 0.2033 | 0.0999 | 0.09973 | 0.1005 |
| anvaka/bench_protein | 0.0621 | 0.04417 | 0.04463 | 0.04503 |
| anvaka/bench_rgg1500 | 0.008767 | 0.0055 | 0.005467 | 0.005433 |
| anvaka/bench_sbm8x50 | 0.1669 | 0.1417 | 0.1423 | 0.1435 |
| anvaka/bench_sciMet | 0.1822 | 0.1293 | 0.1293 | 0.1295 |
| anvaka/bench_yeast | 0.1964 | 0.1337 | 0.1328 | 0.1345 |
| anvaka/countries | 0.05473 | 0.03047 | 0.03123 | 0.0325 |
| anvaka/gen_binary | 0.204 | 0.1216 | 0.1279 | 0.1332 |
| anvaka/gen_groups8x250 | 0.1556 | 0.1345 | 0.1361 | 0.1383 |
| anvaka/gen_pieces300 | 0.1566 | 0.09227 | 0.1014 | 0.1053 |
| anvaka/languages | 0.1986 | 0.085 | 0.0855 | 0.0857 |
| anvaka/london_underground | 0.08407 | 0.03837 | 0.04247 | 0.04627 |
| anvaka/miserables | 0.167 | 0.0861 | 0.08407 | 0.08523 |
| anvaka/ss_08blocks | 0.1505 | 0.1433 | 0.1433 | 0.141 |
| anvaka/ss_1138_bus | 0.1309 | 0.0622 | 0.06443 | 0.06897 |
| anvaka/ss_CSphd | 0.1399 | 0.07313 | 0.075 | 0.0763 |
| anvaka/ss_G11 | 0.02553 | 0.02067 | 0.02077 | 0.0212 |
| anvaka/ss_G43 | 0.2127 | 0.2052 | 0.204 | 0.202 |
| anvaka/ss_Harvard500 | 0.1852 | 0.1096 | 0.1106 | 0.1144 |
| anvaka/ss_NotreDame_yeast | 0.1744 | 0.1153 | 0.1175 | 0.1195 |
| anvaka/ss_SmallW | 0.1372 | 0.1146 | 0.1144 | 0.1126 |
| anvaka/ss_USAir97 | 0.1627 | 0.1078 | 0.1094 | 0.1113 |
| anvaka/ss_bcsstk02 | 0.1662 | 0.1672 | 0.1671 | 0.1672 |
| anvaka/ss_blckhole | 0.118 | 0.07717 | 0.07707 | 0.07713 |
| anvaka/ss_cis_n4c6_b15 | 0.1476 | 0.1103 | 0.1104 | 0.1108 |
| anvaka/ss_dw256A | 0.09077 | 0.046 | 0.06717 | 0.077 |
| anvaka/ss_dwt_419 | 0.02183 | 0.01557 | 0.0155 | 0.0155 |
| anvaka/ss_dwt_512 | 0.03757 | 0.0279 | 0.0278 | 0.0278 |
| anvaka/ss_fs_541_1 | 0.175 | 0.174 | 0.174 | 0.1728 |
| anvaka/ss_gams30a | 0.223 | 0.09377 | 0.09277 | 0.09307 |
| anvaka/ss_lp_share2b | 0.1257 | 0.09763 | 0.09747 | 0.09767 |
| anvaka/ss_lp_ship12s | 0.1702 | 0.143 | 0.143 | 0.1432 |
| anvaka/ss_lshp1882 | 0.01173 | 0.0059 | 0.0059 | 0.0059 |
| anvaka/ss_olm1000 | 0.05027 | 0.0002 | 0.007767 | 0.01753 |
| anvaka/ss_oscil_dcop_01 | 0.0715 | 0.02683 | 0.02793 | 0.0307 |
| anvaka/ss_plat1919 | 0.02527 | 0.01163 | 0.01223 | 0.01257 |
| anvaka/ss_qh882 | 0.08163 | 0.0478 | 0.04833 | 0.04953 |
| anvaka/ss_rajat14 | 0.176 | 0.1596 | 0.1582 | 0.1564 |
| anvaka/ss_sphere3 | 0.08563 | 0.0771 | 0.07833 | 0.08007 |
| anvaka/ss_tols2000 | 0.1824 | 0.1542 | 0.1542 | 0.1541 |
| anvaka/ss_west0497 | 0.1265 | 0.0951 | 0.09577 | 0.0956 |
| anvaka/wordnet_mammals | 0.2201 | 0.0926 | 0.09257 | 0.09323 |
| anvaka/world_metros | 0.0826 | 0.04247 | 0.04373 | 0.0461 |

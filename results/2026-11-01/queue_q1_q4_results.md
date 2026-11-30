## Q1. Pre-pitch win probability against realized outcomes

On 354,488 eligible called pitches in 2,425 games with a recorded final score, the Brier score of our primary count-composed win probability (wp_home_pre_v2) is 0.1597; the direct count-level model (wp_home_pre) 0.1599; Statcast's published home_win_exp 0.1598. Expected calibration error over 20 equal-mass bins: ours 0.0111, Statcast 0.0138. Pitch-level observations within a game are not independent, so these are descriptive comparisons on the same pitches, not tests.

Calibration, ours (20 bins):

        n  predicted  observed
b                             
0   17725     0.0050    0.0079
1   17724     0.0339    0.0456
2   17725     0.0808    0.0987
3   17724     0.1453    0.1670
4   17724     0.2178    0.2394
5   17725     0.2981    0.2895
6   17724     0.3772    0.3758
7   17724     0.4359    0.4256
8   17725     0.5048    0.4922
9   17724     0.5340    0.5399
10  17724     0.5513    0.5618
11  17725     0.5705    0.5729
12  17724     0.6040    0.5860
13  17724     0.6682    0.6391
14  17725     0.7397    0.7326
15  17724     0.8068    0.7875
16  17724     0.8744    0.8596
17  17725     0.9270    0.9255
18  17724     0.9727    0.9681
19  17725     0.9966    0.9970

Calibration, Statcast:

        n  predicted  observed
b                             
0   17725     0.0075    0.0075
1   17724     0.0431    0.0454
2   17725     0.0988    0.0994
3   17724     0.1691    0.1631
4   17724     0.2422    0.2394
5   17725     0.3148    0.2910
6   17724     0.3818    0.3773
7   17724     0.4307    0.4230
8   17725     0.4915    0.4971
9   17724     0.5122    0.5402
10  17724     0.5278    0.5629
11  17725     0.5440    0.5704
12  17724     0.5734    0.5863
13  17724     0.6347    0.6368
14  17725     0.6960    0.7342
15  17724     0.7667    0.7917
16  17724     0.8365    0.8551
17  17725     0.9024    0.9234
18  17724     0.9582    0.9699
19  17725     0.9932    0.9978

## Q2. Value of observed challenges by role, full season

   role    n  overturn  value_pp_per_team_game
 batter 4759     0.489                   0.891
catcher 5607     0.586                   1.184
pitcher  179     0.397                   0.028

Total 2.102 pp per team-game (4,850 team-games). Pitchers made 179 of 10,545 challenges (1.7%) worth 0.028 pp per team-game, so barring pitchers from challenging (the Reds' internal rule) costs at most 1.3% of realized value if no catcher picks up the call, and less if catchers do.

## Q3. Full-season decomposition, benchmark vs observed (pp per team-game; benchmark from a 100-draw run of the published policy: total 2.556 vs observed 2.102)

By inning band:

          val_opt  val_obs  missed  share
inn_band                                 
1-3         1.057    0.702   0.355  0.784
4-6         0.802    0.655   0.146  0.322
7-8         0.443    0.433   0.009  0.021
9+          0.254    0.312  -0.057 -0.127

By side:

      val_opt  val_obs  missed  share
side                                 
bat     1.120    0.891   0.230  0.506
fld     1.436    1.212   0.224  0.494

Side x inning band:

               val_opt  val_obs  missed
side inn_band                          
bat  1-3         0.401    0.264   0.137
     4-6         0.384    0.292   0.092
     7-8         0.203    0.183   0.019
     9+          0.133    0.151  -0.018
fld  1-3         0.656    0.438   0.219
     4-6         0.418    0.363   0.055
     7-8         0.240    0.250  -0.010
     9+          0.121    0.161  -0.039

## Q4. Opening pair candidates

Quero (game 824614):

 game_date home_team away_team  inning  bat_home  team_home  score_diff_home  balls  strikes  outs    role challenger_name      g  pstar_t2  pstar_t1  tokens
2026-04-16       CWS        TB       9         0          1                0      3        2     1 catcher     Edgar Quero 0.3859    0.0094    0.0238       1

Low-value successful challenges, innings 1-4, margin 4+ runs, bases empty, 0-0 or 0-1 count (smallest g first):

 game_date home_team away_team  inning  bat_home  team_home  score_diff_home  balls  strikes  outs    role challenger_name      g  pstar_t2  pstar_t1  tokens
2026-07-18       LAA       DET       2         1          0               -6      0        0     2 catcher  Dillon Dingler 0.0000    1.0000    1.0000       2
2026-08-31       CHC       MIL       4         1          1                7      0        0     1  batter    Alex Bregman 0.0002    0.8862    0.9353       2
2026-09-24       COL        AZ       4         0          1               -8      0        0     0 catcher  Brett Sullivan 0.0003    0.8521    0.9068       1
2026-04-03       COL       PHI       1         0          1               -6      0        0     1 catcher  Hunter Goodman 0.0003    0.9030    0.9395       2
2026-06-01        TB       DET       3         0          0               -6      0        0     1  batter      Colt Keith 0.0003    0.8511    0.9118       2

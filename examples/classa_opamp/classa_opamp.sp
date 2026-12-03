* classa_opamp.sp — canonical class-A op-amp netlist for the area-min layout sample
*
* Topology: Amirhossein7717/low-voltage-cmos-opamp (MIT), two-stage class A.
*   The upstream README calls it class AB; the netlist is class A: M13 is a
*   PMOS current-source load, only M14 is signal-driven.
* Sizing:   examples/classa_opamp/white-line-input.json (per-finger W/L, m).
* Layout:   examples/classa_opamp/area-min.svg (7 group rows, 16 MOS + C1/R1).
* Annotation: role/match/group/layout are PROPOSALS aligned with the white-line
*   groups; the role taxonomy is owned by the analog design team.
*
* Naming: C1 here is C1_CC in the annotated schematic and the upstream netlist.
*   I_BIAS is a bias current source; CL (10 pF) is an external load and is not
*   part of the core area.
*
* This is early planning intent, not DRC/LVS/PEX signoff.
* a2l generic-180 rules are 180 nm; the W/finger warnings for M6/M7/M14 are
* expected because this circuit is 0.8 um. Do not read that area as the
* class-A white-line area (15,766 um2).

.model nmos nmos (LEVEL=1 VTO=0.7 KP=110e-6 LAMBDA=0.01 GAMMA=0.4 PHI=0.7
+ TOX=9.6e-9 CJ=350e-6 CJSW=120e-12 PB=0.8 MJSW=0.33 CGSO=0.046e-9 CGDO=0.046e-9)
.model pmos pmos (LEVEL=1 VTO=-0.7 KP=50e-6 LAMBDA=0.01 GAMMA=0.57 PHI=0.8
+ TOX=9.6e-9 CJ=350e-6 CJSW=120e-12 PB=0.8 MJSW=0.33 CGSO=0.046e-9 CGDO=0.046e-9)

.subckt classa_opamp vinp vinn vout vdd vss ibias

* input pair — layout group IN_DP, 2 rows x 8 fingers, interleaved
M1 n007 vinp n010 vss nmos w=10u l=4u m=8 role=input_pair  match=IN_DP  group=IN_DP  layout=interdigitated
M2 n005 vinn n010 vss nmos w=10u l=4u m=8 role=input_pair  match=IN_DP  group=IN_DP  layout=interdigitated

* PMOS current-source loads — layout group LOAD_P, ratio 2:1:1 (M15 reference)
M15 n002 n002 vdd vdd pmos w=8u l=1u m=16 role=current_mirror match=LOAD_P group=LOAD_P layout=interdigitated
M3  n007 n002 vdd vdd pmos w=8u l=1u m=8  role=current_mirror match=LOAD_P group=LOAD_P layout=interdigitated
M4  n005 n002 vdd vdd pmos w=8u l=1u m=8  role=current_mirror match=LOAD_P group=LOAD_P layout=interdigitated

* folded-branch cascodes — layout group FOLD_P
M6 n011 n006 n007 vdd pmos w=12u l=2u m=20 role=cascode match=FOLD_P group=FOLD_P layout=interdigitated
M7 n012 n006 n005 vdd pmos w=12u l=2u m=20 role=cascode match=FOLD_P group=FOLD_P layout=interdigitated

* NMOS mirror — layout group MIRROR_N
M8 n011 n011 vss vss nmos w=9u l=2u m=12 role=current_mirror match=MIRROR_N group=MIRROR_N layout=interdigitated
M9 n012 n011 vss vss nmos w=9u l=2u m=12 role=current_mirror match=MIRROR_N group=MIRROR_N layout=interdigitated

* PMOS mirror / output current source — layout group MIRROR_P
M11 n003 n006 n004 vdd pmos w=8u l=1u m=30 role=current_mirror match=MIRROR_P group=MIRROR_P layout=interdigitated
M12 n004 n003 vdd vdd pmos w=8u l=1u m=30 role=current_mirror match=MIRROR_P group=MIRROR_P layout=interdigitated
M13 vout n003 vdd vdd pmos w=8u l=1u m=80 role=current_mirror match=MIRROR_P group=MIRROR_P layout=interdigitated

* NMOS bias / tail — layout group BIAS_N
M16 ibias ibias vss vss nmos w=2u l=2u m=81 role=bias         match=BIAS_N group=BIAS_N layout=interdigitated
M5  n010 ibias vss vss nmos w=2u l=2u m=81 role=tail_current match=BIAS_N group=BIAS_N layout=interdigitated
M10 n006 ibias vss vss nmos w=2u l=2u m=97 role=bias         match=BIAS_N group=BIAS_N layout=interdigitated

* output stage — layout group OUT, own DNW2, 8 um from DNW1
M14 vout n012 vss vss nmos w=18u l=1u m=100 role=output_stage group=OUT layout=interdigitated

* bias / compensation passives — inside DNW1 with their own AA ring
R1 n003 n006 3.33k w=2u l=3u m=4 role=bias
C1 vout n012 5p role=compensation

* bias current source — reference only, not a placed block
I_BIAS n002 ibias 100u

.ends classa_opamp

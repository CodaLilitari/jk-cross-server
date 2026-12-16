#include <assert.h>
#include <stdio.h>
#include "AI/jkBotLoadout.h"

int main(void)
{
    jkBotLoadout p;
    assert(jkBotLoadout_Style(NULL)==JKBOT_STYLE_BALANCED);
    assert(jkBotLoadout_Style("balanced")==0 && jkBotLoadout_Style("master")==1);
    assert(jkBotLoadout_Style("competitive")==2);
    assert(jkBotLoadout_Style("unknown")<0);
    assert(!jkBotLoadout_Plan(8,0,-1,&p));
    assert(!jkBotLoadout_Plan(-1,0,0,&p));
    assert(!jkBotLoadout_Plan(9,0,0,&p));
    assert(!jkBotLoadout_Plan(8,2,0,&p));
    assert(!jkBotLoadout_Plan(8,0,3,&p));
    assert(!jkBotLoadout_Plan(8,0,0,NULL));
    int cases=0;
    for (int rank=0; rank<=8; ++rank) for (int dark=0; dark<=1; ++dark)
    for (int style=0; style<=2; ++style) {
        assert(jkBotLoadout_Plan(rank,dark,style,&p));
        int spent=0, side=dark?30:25, opposite=dark?25:30;
        for (int bin=0; bin<35; ++bin) {
            assert(p.stars[bin]>=0 && p.stars[bin]<=4);
            spent+=p.stars[bin];
            if (bin<21 || bin==29 || bin==34) assert(p.stars[bin]==0);
        }
        assert(spent+p.unspent==rank*3);
        assert(p.unspent>=0 && p.rank==rank);
        for (int n=0;n<4;++n) {
            assert(p.stars[opposite+n]==0);
            if (rank<4+n) assert(p.stars[side+n]==0);
        }
        if (!rank) assert(!spent);
        if (rank==8 && style==1) {
            for(int n=0;n<4;++n) assert(p.stars[side+n]==4);
            for(int n=21;n<=24;++n) assert(!p.stars[n]);
            assert(p.unspent==8);
        }
        if (style==2) {
            const int bins[]={21,22,24,dark?31:28,dark?33:25,dark?32:27,23};
            /* Expected levels for each rank in priority order:
               Light: Jump, Speed, Pull, Absorb, Healing, Blinding, Seeing
               Dark:  Jump, Speed, Pull, Grip, Destruction, Lightning, Seeing */
            static const int levels[2][9][7]={
                {{0},
                 {1,1,1,0,0,0,0},
                 {2,2,1,0,0,0,1},
                 {3,3,2,0,0,0,1},
                 {3,3,3,0,2,0,1},
                 {4,4,3,0,3,0,1},
                 {4,4,3,0,3,3,1},
                 {4,4,3,3,3,3,1},
                 {4,4,4,4,4,3,1}},
                {{0},
                 {1,1,1,0,0,0,0},
                 {2,2,1,0,0,0,1},
                 {3,3,2,0,0,0,1},
                 {4,4,3,0,0,0,1},
                 {4,4,3,3,0,0,1},
                 {4,4,3,3,0,3,1},
                 {4,4,3,3,3,3,1},
                 {4,4,4,4,4,3,1}}
            };
            assert(p.unspent==0);
            for (int i=0;i<7;i++) assert(p.stars[bins[i]]==levels[dark][rank][i]);
            assert(spent==rank*3);
        }
        ++cases;
    }
    /* v148 map-size-aware hybrid Force Throw + Lightning loadout:
       - Tier 0 (debris < 12 or debris*10 < items): Throw 0 + Lightning 3
       - Tier 1 (12 <= debris < 25 and debris*10 >= items): Throw 1 + Lightning 2
       - Tier 2 (debris >= 25 and debris*10 >= items): Throw 2 + Lightning 1 */
    assert(jkBotLoadout_ThrowTier(0, 42)==0);
    assert(jkBotLoadout_ThrowTier(4, 115)==0);
    assert(jkBotLoadout_ThrowTier(11, 30)==0);
    assert(jkBotLoadout_ThrowTier(15, 200)==0); /* sparse on huge map */
    assert(jkBotLoadout_ThrowTier(13, 60)==1);
    assert(jkBotLoadout_ThrowTier(15, 50)==1);
    assert(jkBotLoadout_ThrowTier(20, 70)==1);
    assert(jkBotLoadout_ThrowTier(25, 70)==2);
    assert(jkBotLoadout_ThrowTier(31, 60)==2);
    assert(jkBotLoadout_ThrowTier(59, 16)==2);
    for (int tier=0; tier<=2; ++tier) for (int rank=0; rank<=8; ++rank) for (int dark=0; dark<=1; ++dark) {
        assert(jkBotLoadout_PlanEx(rank,dark,JKBOT_STYLE_COMPETITIVE,tier,&p));
        int spent=0;
        for (int bin=0; bin<35; ++bin) {
            assert(p.stars[bin]>=0 && p.stars[bin]<=4);
            spent+=p.stars[bin];
        }
        assert(spent==rank*3 && p.unspent==0);
        if (dark && rank==8) {
            assert(p.stars[21]==4 && p.stars[22]==4 && p.stars[23]==1 && p.stars[24]==4);
            assert(p.stars[31]==4 && p.stars[33]==4);
            assert(p.stars[30]==tier && p.stars[32]==3-tier);
        } else if (!dark) {
            jkBotLoadout p0;
            assert(jkBotLoadout_PlanEx(rank,dark,JKBOT_STYLE_COMPETITIVE,0,&p0));
            for (int bin=0; bin<35; ++bin) assert(p.stars[bin]==p0.stars[bin]);
        }
    }
    puts("Bot loadout: 54 legal rank/side/style combinations, 3-tier hybrid Throw+Lightning PlanEx, and invalid inputs passed.");
    assert(cases==54);
    return 0;
}

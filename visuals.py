"""Procedural low-poly assets; no external downloads required."""
from ursina import *
import random
import math

WOOD=(153,105,65); DARK=(35,43,49); GOLD=(226,178,92)
def part(parent, pos, size, rgb, model='cube', **kw):
    return Entity(parent=parent, model=model, position=pos, scale=size, color=color.rgb32(*rgb), **kw)

def person(parent):
    skin=random.choice([(238,190,150),(181,128,91),(111,76,57),(247,213,183)])
    shirt=random.choice([(43,109,145),(158,69,75),(67,124,95),(200,151,62),(92,78,138)])
    hair=random.choice([(43,31,27),(92,59,37),(175,125,65)])
    root=Entity(parent=parent)
    part(root,(0,.20,0),(.43,.60,.27),shirt,'cube')
    part(root,(0,.56,0),(.13,.15,.13),skin,'sphere')
    part(root,(0,.73,0),(.32,.36,.30),skin,'sphere')
    part(root,(0,.83,.025),(.34,.23,.32),hair,'sphere')
    for x in [-.065,.065]:
        part(root,(x,.75,-.139),(.032,.035,.022),(35,28,24),'sphere')
    limbs=[]
    for side in [-1,1]:
        arm=Entity(parent=root,position=(side*.28,.42,0))
        part(arm,(0,-.16,0),(.15,.35,.16),shirt,'sphere')
        part(arm,(0,-.35,0),(.13,.18,.13),skin,'sphere')
        leg=Entity(parent=root,position=(side*.115,-.10,0))
        part(leg,(0,-.30,0),(.19,.60,.20),(44,53,70),'cube')
        part(leg,(0,-.62,-.04),(.21,.15,.33),(232,232,222))
        limbs.append((arm,leg))
    return root,limbs

def animate_person(root, limbs, phase, moving, seated=False):
    root.y=-.26 if seated else (.025*abs(math.sin(phase)) if moving else 0)
    for i,(arm,leg) in enumerate(limbs):
        swing=math.sin(phase+i*math.pi)*28 if moving else 0
        arm.rotation_x=swing if not seated else -25
        leg.rotation_x=-swing if not seated else -75

def decorate_room():
    # Thin floor seams and alternating warm wood planks.
    for i in range(15):
        for j in range(6):
            shade=117+((i*17+j*13)%29)
            part(scene,(-7+i,.008,-7.5+j*3),(.985,.015,2.98),(shade+36,shade,shade-28))
    for x in [-7.26,7.26]:
        part(scene,(x,.14,0),(.12,.28,17.7),DARK)
        part(scene,(x,2.95,0),(.13,.12,17.7),GOLD)
    part(scene,(0,.14,8.76),(14.6,.28,.12),DARK)
    for x in [-5,0,5]:
        for z in [-6,0,6]:
            part(scene,(x,4.10,z),(2.2,.12,.42),DARK)
            part(scene,(x,4.025,z),(2.05,.035,.31),(255,245,213))
    for x in [-6.8,6.8]:
        part(scene,(x,.27,7.95),(.46,.54,.46),DARK,'cube')
        for i in range(5):
            part(scene,(x+math.sin(i*2)*.16,.65+i*.08,7.95+math.cos(i*2)*.14),(.32,.62,.22),(52,112+i*9,70),'sphere',rotation_z=(i-2)*18)
    for x in [-7.1,-4,-1.7,1.7,4,7.1]:
        part(scene,(x,2.15,-8.73),(.09,4.25,.12),DARK)
    part(scene,(0,3.15,-8.73),(14.3,.10,.12),DARK)
    part(scene,(0,.035,-6.9),(2.8,.045,1.35),(40,60,65))

def furnish_shelf(s):
    # Invisible interaction volume stays intact; real shelving is decorative.
    s.color=color.rgba(0,0,0,0)
    part(s,(.40,0,0),(.18,1,1),WOOD)
    for z in [-.48,.48]: part(s,(0,0,z),(.95,1,.045),DARK)
    for y in [-.48,-.06,.28,.48]:
        part(s,(0,y,0),(1,.045,1),WOOD)
        part(s,(-.49,y,0),(.045,.07,1),GOLD)

def furnish_table(t):
    t.color=color.rgba(0,0,0,0)
    part(t,(0,.43,0),(1,.15,1),WOOD)
    for x in [-.40,.40]:
        for z in [-.39,.39]: part(t,(x,-.08,z),(.07,.85,.10),DARK)
    for side in [-1,1]:
        part(t,(0,.03,side*.81),(.34,.12,.40),DARK)
        part(t,(0,.45,side*1.0),(.34,.70,.08),DARK)
        for x in [-.12,.12]:
            for z in [-.12,.12]: part(t,(x,-.24,side*.81+z),(.04,.46,.055),WOOD)

def furnish_counter(c):
    part(c,(0,.49,0),(1.06,.09,1.13),DARK)
    part(c,(0,-.23,-.51),(.91,.48,.04),WOOD)
    for x in [-.35,-.12,.12,.35]: part(c,(x,-.23,-.54),(.018,.45,.018),GOLD)
    part(c,(-.22,.62,-.05),(.24,.20,.06),DARK)
    part(c,(-.22,.63,-.085),(.21,.15,.02),(90,182,165))

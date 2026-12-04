"""Generate a closed, asymmetric STL for an end-to-end workstation smoke test."""
from math import cos, sin, tau
from pathlib import Path
import struct


def write_sample(path):
    path = Path(path)
    segments, rings = 84, 23

    def vertex(j,i):
        t, a = j/rings, tau*(i%segments)/segments
        radius = 6+1.1*sin(4*a+2*t)+.8*cos(t*tau)
        return radius*cos(a)+2*t, .8*radius*sin(a), 15*t

    faces = []
    for i in range(segments):
        faces.extend([((0,0,0),vertex(0,i+1),vertex(0,i)),
                      ((2,0,15),vertex(rings,i),vertex(rings,i+1))])
        for j in range(rings):
            a,b,c,d = vertex(j,i),vertex(j,i+1),vertex(j+1,i+1),vertex(j+1,i)
            faces.extend([(a,b,c),(a,c,d)])
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as stream:
        stream.write(b"generated fluted column".ljust(80,b"\0")+struct.pack("<I",len(faces)))
        for a,b,c in faces:
            stream.write(struct.pack("<12fH",0,0,0,*a,*b,*c,0))
    return path

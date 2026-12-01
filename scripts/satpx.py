import math
z,X0,Y0,W,H=[int(v) for v in open('sat/meta.txt').read().split()]
def px(lat,lon):
    n=2**z; x=(lon+180)/360*n; y=(1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n
    return (x-X0)*256,(y-Y0)*256
def ll(px_,py_):
    n=2**z; x=px_/256+X0; y=py_/256+Y0
    lon=x/n*360-180; lat=math.degrees(math.atan(math.sinh(math.pi*(1-2*y/n)))); return lat,lon

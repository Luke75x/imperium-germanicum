// Nahtlose Materialkacheln (Unterlagen und Blätter) für das themenbasierte Design. Aufruf: ./texturen <zielordner> [name]
#include "kern.h"
static const int N=1024;
static F fb(F u,F v,F w,int p,int o=5){return fbm(V(u*p,v*p,w),o,p);} // periodisch in u,v
static F fbx(F u,F v,int pu,int pv,F w,int o=4){/* verschieden gestreckt: zwei Perioden */F r=0,a=.5,n=0;for(int i=0;i<o;i++){F x=u*pu,y=v*pv;int X=floorf(x),Y=floorf(y);F fx=x-X,fy=y-Y;fx=fx*fx*(3-2*fx);fy=fy*fy*(3-2*fy);auto h=[&](int i2,int j){return h3(wr(X+i2,pu),wr(Y+j,pv),(int)(w*13)+i*7);};r+=a*mix(mix(h(0,0),h(1,0),fx),mix(h(0,1),h(1,1),fx),fy);n+=a;a*=.5;pu*=2;pv*=2;}return r/n;}
struct P{V c;F h;F s;};
static V g2(V c){auto g=[](F x){x=clampf(x,0,1);return x<=.0031308f?12.92f*x:1.055f*powf(x,1/2.4f)-.055f;};return V(g(c.x),g(c.y),g(c.z));}
static void kachel(const std::string&d,const char*name,F tiefe,F glanz,std::function<P(F,F)> f){vector<P> b(N*N);for(int y=0;y<N;y++)for(int x=0;x<N;x++)b[y*N+x]=f((x+.5f)/N,(y+.5f)/N);FILE*o=fopen((d+"/"+name+".ppm").c_str(),"wb");fprintf(o,"P6\n%d %d\n255\n",N,N);V L=norm(V(-.5f,-.7f,.9f)),H=norm(L+V(0,0,1));
 for(int y=0;y<N;y++)for(int x=0;x<N;x++){P&p=b[y*N+x];F dx=b[y*N+(x+1)%N].h-b[y*N+(x+N-1)%N].h,dy=b[(y+1)%N*N+x].h-b[(y+N-1)%N*N+x].h;V n=norm(V(-dx*tiefe,-dy*tiefe,1));F l=dot(n,L)/L.z;F sp=powf(max(0.f,dot(n,H)),40)-powf(H.z,40);V c=g2(p.c*clampf(l,.2f,1.9f)+V(sp*glanz*p.s));F dz=((x*37+y*101)%17)/17.f-.5f;unsigned char q[3]={(unsigned char)clampf(c.x*255+dz+.5f,0,255),(unsigned char)clampf(c.y*255+dz+.5f,0,255),(unsigned char)clampf(c.z*255+dz+.5f,0,255)};fwrite(q,1,3,o);}fclose(o);}
static P holz(F u,F v,V d,V l,int dielen,F fugen){F y=v*dielen;int k=floorf(y);F r=h3(k,3,5),fy=y-k;F uu=u+r;uu-=floorf(uu);F w=fbx(uu,v,2,24,k*1.7f,4);F ring=fbx(uu,v,1,dielen*3,k+.3f,3)*9+w*2.2f;F s=ring-floorf(ring);s=s<.75f?s/.75f:(1-s)/.25f;F pore=fbx(uu,v,18,420,k+2,2),fein=fbx(uu,v,6,200,k+5,3);F po=ss(.66f,.85f,pore);V c=mix(d,l,clampf(s*.42f+fein*.45f+w*.25f-.12f,0,1))*(.8f+.4f*r);F fu=min(fy,1-fy)*N/dielen;F ra=fugen>0?ss(0,fugen,fu):1;P p;p.c=c*(1-.4f*po)*(.12f+.88f*ra);p.h=-po*.35f+fein*.3f+(fugen>0?min(fu,fugen*1.8f)*.35f:0);p.s=1-po;return p;}
static P leder(F u,F v,V c){F d2;F wx=fb(u,v,1,12,3)*.5f,wy=fb(u,v,9,12,3)*.5f;F d=zelle(V((u)*110+wx*3,(v)*110+wy*3,0),d2,110);F e=ss(0,.4f,d2-d);F d4,d3=zelle(V(u*34+wx*2,v*34+wy*2,0),d4,34);F e2=ss(0,.16f,d4-d3);F g=fb(u,v,3,4,5);P p;p.c=c*(.62f+.3f*e+.75f*(g-.42f))*(.84f+.16f*e2);p.h=e*1.3f+e2*1.1f+g*3;p.s=e;return p;}
static P marmor(F u,F v,V a,V b,F st){F wx=fb(u,v,1,3,6)-.5f,wy=fb(u,v,5,3,6)-.5f;F x=u+wx*.55f,y=v+wy*.55f;auto wr1=[](F t){return t-floorf(t);};x=wr1(x);y=wr1(y);F v1=fabsf(fb(x,y,3,2,5)-.5f),v2=fabsf(fb(x,y,7,5,5)-.5f),v3=fabsf(fb(x,y,11,11,4)-.5f);F di=ss(.36f,.62f,fb(u,v,2,3,4));F k=(1-ss(0,.011f,v1))*.85f*di+(1-ss(0,.055f,v1))*.28f*di+(1-ss(0,.011f,v2))*.4f*di*di+(1-ss(0,.012f,v3))*.1f;F wo=ss(.3f,.75f,fb(u,v,8,3,5));P p;p.c=mix(mix(a,mix(a,b,.13f),wo),b,clampf(k*st,0,1));p.h=0;p.s=1;return p;}
int main(int n,char**v){std::string d=v[1];auto an=[&](const char*q){return n<3||!strcmp(v[2],q);};
 if(an("mahagoni"))kachel(d,"mahagoni",1.2f,.25f,[](F u,F q){return holz(u,q,hex(0x200d07),hex(0x6d3a1e),4,2.2f);});
 if(an("nussbaum"))kachel(d,"nussbaum",1.2f,.2f,[](F u,F q){return holz(u,q,hex(0x1d100a),hex(0x57351d),5,2.2f);});
 if(an("eiche"))kachel(d,"eiche",1.1f,.15f,[](F u,F q){return holz(u,q,hex(0x6a421e),hex(0xb07e44),6,2.2f);});
 if(an("ebenholz"))kachel(d,"ebenholz",1.2f,.3f,[](F u,F q){return holz(u,q,hex(0x0a0605),hex(0x2a1710),4,2.0f);});
 if(an("leder_gruen"))kachel(d,"leder_gruen",1.1f,.16f,[](F u,F q){return leder(u,q,hex(0x1b4a33));});
 if(an("leder_blau"))kachel(d,"leder_blau",1.1f,.16f,[](F u,F q){return leder(u,q,hex(0x1e2c50));});
 if(an("leder_schwarz"))kachel(d,"leder_schwarz",1.1f,.2f,[](F u,F q){return leder(u,q,hex(0x1b1a19));});
 if(an("filz"))kachel(d,"filz",.6f,0,[](F u,F q){F g=fb(u,q,2,6,4),f=fb(u,q,7,180,3),k=fb(u,q,9,60,3);P p;p.c=hex(0x3f4a2d)*(.6f+.35f*g+.45f*f);p.h=f*2.4f+k*2;p.s=0;return p;});
 if(an("samt"))kachel(d,"samt",.5f,0,[](F u,F q){F g=fb(u,q,2,4,5),f=fb(u,q,7,200,2);F x=fabsf(u*4-floorf(u*4)-.5f),y=fabsf(q*4-floorf(q*4)-.5f);F ra=fabsf(x+y-.5f);F orn=1-ss(.012f,.02f,ra);F r2=sqrtf(x*x+y*y);F bl=1-ss(.02f,.03f,fabsf(r2-.16f-.05f*cosf(atan2f(y,x)*4)));P p;p.c=hex(0x551426)*(.5f+.5f*g+.22f*f)*(1+.55f*max(orn,bl));p.h=f*1.6f;p.s=0;return p;});
 if(an("stahl"))kachel(d,"stahl",.25f,.3f,[](F u,F q){F f=fbx(u,q,3,700,1,2),g=fb(u,q,4,3,4);P p;p.c=hex(0x43484e)*(.72f+.4f*f+.35f*(g-.45f));p.h=f*1.2f;p.s=1;return p;});
 if(an("stahl_hell"))kachel(d,"stahl_hell",.35f,.25f,[](F u,F q){F f=fbx(u,q,3,640,1,2),g=fb(u,q,4,3,4);P p;p.c=hex(0xdfe3e6)*(.82f+.18f*f+.12f*(g-.45f));p.h=f;p.s=1;return p;});
 if(an("hammer"))kachel(d,"hammer",.5f,.5f,[](F u,F q){F d2,k=zelle(V(u*70+fb(u,q,1,20,2),q*70+fb(u,q,5,20,2),0),d2,70);F g=fb(u,q,3,3,4);P p;p.c=hex(0x7f9187)*(.8f+.3f*g);p.h=-ss(0,.9f,k)*3.2f;p.s=1;return p;});
 if(an("putz_dunkel"))kachel(d,"putz_dunkel",.5f,.25f,[](F u,F q){F g=fb(u,q,2,30,5),k=fb(u,q,5,4,4);P p;p.c=hex(0x2a2d32)*(.7f+.4f*k);p.h=g*3;p.s=.6f;return p;});
 if(an("matte"))kachel(d,"matte",.4f,.05f,[](F u,F q){F g=fb(u,q,2,220,2),k=fb(u,q,5,4,4);F gx=fabsf(u*16-roundf(u*16))/16*N,gy=fabsf(q*16-roundf(q*16))/16*N;F hx=fabsf(u*128-roundf(u*128))/128*N;F gr=fabsf(u*4-roundf(u*4))/4*N,hr=fabsf(q*4-roundf(q*4))/4*N;F li=max(1-ss(.5f,1.1f,min(gx,gy)),0.f)*.3f+(1-ss(.8f,1.6f,min(gr,hr)))*.4f;(void)hx;P p;p.c=mix(hex(0x245c4b)*(.75f+.3f*k+.12f*g),hex(0xcfe6d8),li*.55f);p.h=g*1.5f;p.s=.3f;return p;});
 if(an("papier"))kachel(d,"papier",.15f,0,[](F u,F q){F g=fb(u,q,2,3,5),f=fb(u,q,7,150,3),k=fbx(u,q,40,160,3,2);P p;p.c=hex(0xf6efdf)*(.965f+.05f*(g-.5f)+.02f*k);p.h=f*1.6f+k*.6f;p.s=0;return p;});
 if(an("buetten"))kachel(d,"buetten",.2f,0,[](F u,F q){F g=fb(u,q,2,3,6),f=fb(u,q,7,120,4);F fl=ss(.66f,.8f,fb(u,q,11,9,5));P p;p.c=mix(hex(0xefe3c4)*(.93f+.12f*(g-.45f)),hex(0xc9a86c),fl*.25f);p.h=f*2;p.s=0;return p;});
 if(an("karton"))kachel(d,"karton",.2f,0,[](F u,F q){F g=fb(u,q,2,4,5),f=fb(u,q,7,160,3),k=fbx(u,q,220,30,3,2);P p;p.c=hex(0xead6ac)*(.93f+.1f*(g-.45f)+.05f*k);p.h=f*1.8f;p.s=0;return p;});
 if(an("stein"))kachel(d,"stein",0,0,[](F u,F q){return marmor(u,q,hex(0xf3f1ec),hex(0x8d867d),.75f);});
 if(an("stein_schwarz"))kachel(d,"stein_schwarz",0,0,[](F u,F q){return marmor(u,q,hex(0x121314),hex(0xbcb3a2),.75f);});
 if(an("stein_gruen"))kachel(d,"stein_gruen",0,0,[](F u,F q){return marmor(u,q,hex(0x10302a),hex(0x9cbcaa),.7f);});
 if(an("messing"))kachel(d,"messing",.4f,.3f,[](F u,F q){F f=fbx(u,q,3,620,1,2),g=fb(u,q,4,3,4);P p;p.c=hex(0xc39a4e)*(.75f+.28f*f+.25f*(g-.45f));p.h=f;p.s=1;return p;});
}

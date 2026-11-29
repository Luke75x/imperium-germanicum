// Kleiner Path-Tracer für die Kulissen des themenbasierten Designs (themen.py). Kein Fremdcode, keine Abhängigkeiten.
// Dreiecke + BVH, GGX/Diffus/Durchschein-Glas, Licht mit MIS, zwei Lichtgruppen (0 Raum, 1 Lampen) → Tag- und Abendfassung aus einem Lauf.
#pragma once
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <string>
#include <algorithm>
#include <functional>
#include <thread>
#include <atomic>
#include <cstdint>
using std::vector; using std::min; using std::max;
typedef float F;
const F PI=3.14159265f;
struct V{F x,y,z;V(F a=0):x(a),y(a),z(a){}V(F a,F b,F c):x(a),y(b),z(c){}};
inline V operator+(V a,V b){return V(a.x+b.x,a.y+b.y,a.z+b.z);}inline V operator-(V a,V b){return V(a.x-b.x,a.y-b.y,a.z-b.z);}
inline V operator*(V a,V b){return V(a.x*b.x,a.y*b.y,a.z*b.z);}inline V operator*(V a,F s){return V(a.x*s,a.y*s,a.z*s);}inline V operator*(F s,V a){return a*s;}
inline V operator/(V a,F s){return a*(1/s);}inline V operator-(V a){return V(-a.x,-a.y,-a.z);}
inline V& operator+=(V&a,V b){a=a+b;return a;}
inline F dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}inline V cross(V a,V b){return V(a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x);}
inline F len(V a){return sqrtf(dot(a,a));}inline V norm(V a){F l=len(a);return l>0?a/l:a;}
inline V mix(V a,V b,F t){return a*(1-t)+b*t;}inline F mix(F a,F b,F t){return a*(1-t)+b*t;}
inline F clampf(F x,F a,F b){return x<a?a:x>b?b:x;}inline F ss(F a,F b,F x){F t=clampf((x-a)/(b-a),0,1);return t*t*(3-2*t);}
inline V hex(unsigned c){auto f=[](unsigned u){F s=u/255.f;return s<=.04045f?s/12.92f:powf((s+.055f)/1.055f,2.4f);};return V(f(c>>16&255),f(c>>8&255),f(c&255));}
inline F maxc(V a){return max(a.x,max(a.y,a.z));}inline F lum(V a){return .2126f*a.x+.7152f*a.y+.0722f*a.z;}
struct Rng{uint32_t s;F operator()(){s^=s<<13;s^=s>>17;s^=s<<5;return (s>>8)*(1.f/16777216.f);}};
// ---- Rauschen (per = Periode für nahtlose Kacheln, 0 = keine)
inline F h3(int x,int y,int z){uint32_t h=x*374761393u+y*668265263u+z*2147483647u;h=(h^(h>>13))*1274126177u;h^=h>>16;return (h&0xffffff)/16777215.f;}
inline int wr(int a,int p){if(!p)return a;a%=p;return a<0?a+p:a;}
inline F vn(V p,int per=0){int x=floorf(p.x),y=floorf(p.y),z=floorf(p.z);F a=p.x-x,b=p.y-y,c=p.z-z;a=a*a*a*(a*(a*6-15)+10);b=b*b*b*(b*(b*6-15)+10);c=c*c*c*(c*(c*6-15)+10);
 F r=0;for(int i=0;i<8;i++){int X=i&1,Y=i>>1&1,Z=i>>2&1;r+=(X?a:1-a)*(Y?b:1-b)*(Z?c:1-c)*h3(wr(x+X,per),wr(y+Y,per),wr(z+Z,per));}return r;}
inline F fbm(V p,int o=5,int per=0){F r=0,a=.5,n=0;for(int i=0;i<o;i++){r+=a*vn(p,per);n+=a;a*=.5;p=p*2+V(per?0:3.7f,per?0:1.3f,per?0:8.1f);per*=2;}return r/n;}
inline F zelle(V p,F&d2,int per=0){int x=floorf(p.x),y=floorf(p.y);F d=9;d2=9;for(int j=-1;j<2;j++)for(int i=-1;i<2;i++){int cx=wr(x+i,per),cy=wr(y+j,per);
 F px=x+i+h3(cx,cy,7),py=y+j+h3(cx,cy,19);F q=(px-p.x)*(px-p.x)+(py-p.y)*(py-p.y);if(q<d){d2=d;d=q;}else if(q<d2)d2=q;}d=sqrtf(d);d2=sqrtf(d2);return d;}
// ---- Material
enum Tex{T_GLATT,T_HOLZ,T_MARMOR,T_LEDER,T_STOFF,T_GEBUERSTET,T_PAPIER,T_KARTE,T_PUTZ,T_ZIFFER,T_WOLKE,T_SEITEN,T_LANDKARTE,T_WELTKARTE,T_NUSSBAUM,T_SACK,T_BLAUPAUSE,T_GEMAELDE,T_UHR,T_INSTR};
struct M{V a=V(.8f);F r=.5f;F met=0,coat=1,trans=0,glas=0;int tex=0;V b=V(0);F sk=1,bump=0;V em=V(0);int grp=1;V innen=V(-1);};
V farbe(const M&m,V t,F&r,F&h);
inline V farbeNur(const M&m,V t){F r=m.r,h=0;return farbe(m,t,r,h);}
// ---- Szene
struct Tri{V p0,e1,e2,n0,n1,n2,t0,t1,t2;int m;};
struct X{V x=V(1,0,0),y=V(0,1,0),z=V(0,0,1),t=V(0);V pt(V p)const{return x*p.x+y*p.y+z*p.z+t;}V n(V p)const{return x*p.x+y*p.y+z*p.z;}};
inline X mul(const X&a,const X&b){X r;r.x=a.n(b.x);r.y=a.n(b.y);r.z=a.n(b.z);r.t=a.pt(b.t);return r;}
inline X Tr(F x,F y,F z){X r;r.t=V(x,y,z);return r;}
inline X Ry(F g){F a=g*PI/180,c=cosf(a),s=sinf(a);X r;r.x=V(c,0,-s);r.z=V(s,0,c);return r;}
inline X Rx(F g){F a=g*PI/180,c=cosf(a),s=sinf(a);X r;r.y=V(0,c,s);r.z=V(0,-s,c);return r;}
inline X Rz(F g){F a=g*PI/180,c=cosf(a),s=sinf(a);X r;r.x=V(c,s,0);r.y=V(-s,c,0);return r;}
inline X Sk(F s){X r;r.x=V(s,0,0);r.y=V(0,s,0);r.z=V(0,0,s);return r;}
struct Szene{vector<Tri> t;vector<M> mat;vector<X> st{X()};
 V env0=V(.25f),env1=V(.25f);  // Umgebung unten/oben (Gruppe 0)
 V kam=V(0,3.1f,15),ziel=V(0,1.75f,0);F breite=24;F blende=.04f,fokus=15;
 F belT=1.4f,lampT=1,belA=.2f,lampA=1.9f;V tonA=V(.62f,.8f,1.2f);
 int mt(const M&m){mat.push_back(m);return mat.size()-1;}
 void push(const X&x){st.push_back(mul(st.back(),x));}void pop(){st.pop_back();}
 void tri(V a,V b,V c,V na,V nb,V nc,int m,V ta,V tb,V tc){const X&x=st.back();Tri q;q.p0=x.pt(a);q.e1=x.pt(b)-q.p0;q.e2=x.pt(c)-q.p0;if(len(cross(q.e1,q.e2))<1e-9f)return;
  q.n0=norm(x.n(na));q.n1=norm(x.n(nb));q.n2=norm(x.n(nc));V g=cross(q.e1,q.e2);if(dot(g,q.n0+q.n1+q.n2)<0){std::swap(q.e1,q.e2);std::swap(q.n1,q.n2);std::swap(tb,tc);}q.t0=ta;q.t1=tb;q.t2=tc;q.m=m;t.push_back(q);}
 // Gitterfläche f(u,v) mit glatten Normalen
 void netz(int nu,int nv,int m,std::function<V(F,F)> f,std::function<V(F,F)> tex=nullptr){vector<V> P((nu+1)*(nv+1)),N(P.size()),T(P.size());auto id=[&](int i,int j){return j*(nu+1)+i;};
  for(int j=0;j<=nv;j++)for(int i=0;i<=nu;i++){F u=(F)i/nu,v=(F)j/nv,e=1e-3f;P[id(i,j)]=f(u,v);V du=f(min(1.f,u+e),v)-f(max(0.f,u-e),v),dv=f(u,min(1.f,v+e))-f(u,max(0.f,v-e));V n=cross(du,dv);
   if(len(n)<1e-12f){du=f(min(1.f,u+.02f),clampf(v,.02f,.98f))-f(max(0.f,u-.02f),clampf(v,.02f,.98f));dv=f(u,min(1.f,v+.02f))-f(u,max(0.f,v-.02f));n=cross(du,dv);}
   N[id(i,j)]=norm(n);T[id(i,j)]=tex?tex(u,v):P[id(i,j)];}
  for(int j=0;j<nv;j++)for(int i=0;i<nu;i++){int a=id(i,j),b=id(i+1,j),c=id(i+1,j+1),d=id(i,j+1);tri(P[a],P[b],P[c],N[a],N[b],N[c],m,T[a],T[b],T[c]);tri(P[a],P[c],P[d],N[a],N[c],N[d],m,T[a],T[c],T[d]);}}
 void viereck(V a,V b,V c,V d,int m){V n=norm(cross(b-a,d-a));tri(a,b,c,n,n,n,m,a,b,c);tri(a,c,d,n,n,n,m,a,c,d);}
 // Bildfläche: Texturkoordinaten 0..1 (z=0)
 void bild(V a,V b,V c,V d,int m){V n=norm(cross(b-a,d-a));tri(a,b,c,n,n,n,m,V(0,0,0),V(1,0,0),V(1,1,0));tri(a,c,d,n,n,n,m,V(0,0,0),V(1,1,0),V(0,1,0));}
 // Scheibe (Texturkoordinaten 0..1)
 void scheibe(V c,F r,int m,int n=72){V nn(0,0,1);auto q=[&](F a){return V(c.x+r*cosf(a),c.y+r*sinf(a),c.z);};auto u=[&](F a){return V(.5f+.5f*cosf(a),.5f+.5f*sinf(a),0);};for(int i=0;i<n;i++){F a=2*PI*i/n,b=2*PI*(i+1)/n;tri(c,q(a),q(b),nn,nn,nn,m,V(.5f,.5f,0),u(a),u(b));}}
 void kasten(V c,V h,F r,int m){r=min(r,.49f*min(h.x,min(h.y,h.z))*2);F g[10];auto rnd=[&](F H){for(int i=0;i<5;i++){F k=r*(1-cosf(PI/2*i/4))*1.f;g[i]=-H+k*1.f;g[9-i]=H-k;}if(r<=0){g[0]=-H;for(int i=1;i<9;i++)g[i]=-H+2*H*i/9.f;g[9]=H;}};
  V hi=h-V(r);for(int ax=0;ax<3;ax++)for(int s=-1;s<=1;s+=2){F gu[10],gv[10];F H0=ax==0?h.y:ax==1?h.z:h.x,H1=ax==0?h.z:ax==1?h.x:h.y;rnd(H0);memcpy(gu,g,sizeof g);rnd(H1);memcpy(gv,g,sizeof g);F Hn=(ax==0?h.x:ax==1?h.y:h.z)*s;
   V P[10][10],N[10][10];for(int i=0;i<10;i++)for(int j=0;j<10;j++){V p;if(ax==0)p=V(Hn,gu[i],gv[j]);else if(ax==1)p=V(gv[j],Hn,gu[i]);else p=V(gu[i],gv[j],Hn);
    V in(clampf(p.x,-hi.x,hi.x),clampf(p.y,-hi.y,hi.y),clampf(p.z,-hi.z,hi.z));V n=norm(p-in);if(r<=0){n=V(ax==0?s:0,ax==1?s:0,ax==2?s:0);P[i][j]=p;}else P[i][j]=in+n*r;N[i][j]=n;}
   for(int i=0;i<9;i++)for(int j=0;j<9;j++){tri(c+P[i][j],c+P[i+1][j],c+P[i+1][j+1],N[i][j],N[i+1][j],N[i+1][j+1],m,c+P[i][j],c+P[i+1][j],c+P[i+1][j+1]);tri(c+P[i][j],c+P[i+1][j+1],c+P[i][j+1],N[i][j],N[i+1][j+1],N[i][j+1],m,c+P[i][j],c+P[i+1][j+1],c+P[i][j+1]);}}}
 // Drehkörper um y; Profil von unten nach oben (r,y); Kanten > 35° bleiben scharf
 void dreh(const vector<V>&p,int m,int seg=64){int n=p.size();for(int k=0;k+1<n;k++){V d=norm(p[k+1]-p[k]);V nn(d.y,-d.x,0);auto nb=[&](int i,int j,V base){if(i<0||j>=n)return base;V e=norm(p[j]-p[i]);V en(e.y,-e.x,0);return dot(en,base)>.8f?norm(en+base):base;};
   V n0=nb(k-1,k,nn),n1=nb(k+1,k+2,nn);if(k==0)n0=nn;if(k+2>=n)n1=nn;for(int i=0;i<seg;i++){F a=2*PI*i/seg,b=2*PI*(i+1)/seg;auto P=[&](V q,F w){return V(q.x*cosf(w),q.y,q.x*sinf(w));};
    V A=P(p[k],a),B=P(p[k],b),C=P(p[k+1],b),D=P(p[k+1],a),NA=P(n0,a),NB=P(n0,b),NC=P(n1,b),ND=P(n1,a);tri(A,B,C,NA,NB,NC,m,A,B,C);tri(A,C,D,NA,NC,ND,m,A,C,D);}}}
 void zyl(V c,F r,F h,F f,int m,int seg=64){push(Tr(c.x,c.y,c.z));f=min(f,min(r,h/2)*.98f);vector<V> p{V(0,0,0),V(r-f,0,0)};for(int i=1;i<5;i++){F a=PI/2*i/4;p.push_back(V(r-f+f*sinf(a),f-f*cosf(a),0));}p.push_back(V(r,h-f,0));for(int i=1;i<5;i++){F a=PI/2*i/4;p.push_back(V(r-f+f*cosf(a),h-f+f*sinf(a),0));}p.push_back(V(0,h,0));dreh(p,m,seg);pop();}
 void kugel(V c,F r,int m,int seg=48){push(Tr(c.x,c.y,c.z));vector<V> p;for(int i=0;i<=24;i++){F a=-PI/2+PI*i/24;p.push_back(V(r*cosf(a),r*sinf(a),0));}dreh(p,m,seg);pop();}
 void rohr(const vector<V>&q,F r,int m,int seg=20,bool zu=false){int n=q.size();V up=fabsf(norm(q[1]-q[0]).y)>.9f?V(1,0,0):V(0,1,0);vector<V> A,B;for(int i=0;i<n;i++){V d=norm(zu?q[(i+1)%n]-q[(i+n-1)%n]:q[min(i+1,n-1)]-q[max(i-1,0)]);V s=norm(cross(up,d));up=cross(d,s);A.push_back(s);B.push_back(up);}
  for(int i=0;i<(zu?n:n-1);i++){int k=(i+1)%n;for(int j=0;j<seg;j++){F a=2*PI*j/seg,b=2*PI*(j+1)/seg;auto N=[&](int e,F w){return A[e]*cosf(w)+B[e]*sinf(w);};V n0=N(i,a),n1=N(i,b),n2=N(k,b),n3=N(k,a);V p0=q[i]+n0*r,p1=q[i]+n1*r,p2=q[k]+n2*r,p3=q[k]+n3*r;tri(p0,p1,p2,n0,n1,n2,m,p0,p1,p2);tri(p0,p2,p3,n0,n2,n3,m,p0,p2,p3);}}
  if(!zu){kugel(q[0],r,m,seg);kugel(q[n-1],r,m,seg);}}
 void ring(V c,V ax,F R,F r,int m,int n=72,int seg=16){ax=norm(ax);V u=norm(cross(fabsf(ax.y)>.9f?V(1,0,0):V(0,1,0),ax)),w=cross(ax,u);vector<V> q;for(int i=0;i<n;i++){F a=2*PI*i/n;q.push_back(c+u*(R*cosf(a))+w*(R*sinf(a)));}rohr(q,r,m,seg,true);}
 // Prisma: Vieleck in xy (gegen den Uhrzeigersinn, konvex), Tiefe z0..z1
 void prisma(const vector<V>&p,F z0,F z1,int m){int n=p.size();for(int i=1;i+1<n;i++){V a(p[0].x,p[0].y,z1),b(p[i].x,p[i].y,z1),c(p[i+1].x,p[i+1].y,z1);V nn(0,0,1);tri(a,b,c,nn,nn,nn,m,a,b,c);V k(0,0,z0-z1);tri(a+k,b+k,c+k,-nn,-nn,-nn,m,a+k,b+k,c+k);}
  for(int i=0;i<n;i++){V a=p[i],b=p[(i+1)%n];V d=norm(b-a),nn(d.y,-d.x,0);V A(a.x,a.y,z0),B(b.x,b.y,z0),C(b.x,b.y,z1),D(a.x,a.y,z1);tri(A,B,C,nn,nn,nn,m,A,B,C);tri(A,C,D,nn,nn,nn,m,A,C,D);}}
};
void rendern(Szene&s,const char*aus,int W,int H,int spp);

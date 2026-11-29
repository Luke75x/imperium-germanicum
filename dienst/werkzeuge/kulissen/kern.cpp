#include "kern.h"
// ---------------------------------------------------------------- Texturen (r = Rauheit, h = Höhe fürs Relief)
static V holz(V p,V d,V l,F sk,F&r,F&h){p=p*sk;V q(p.x*.35f,p.y*2.2f,p.z*2.2f);F w=fbm(q*.9f+V(1.3f,0,0),4);F ringe=sqrtf((p.y+3.1f)*(p.y+3.1f)+(p.z+1.7f)*(p.z+1.7f))*2.6f+w*3.2f+fbm(V(p.x*.12f,p.y*.6f,p.z*.6f),3)*5;F s=ringe-floorf(ringe);s=s<.8f?s/.8f:(1-s)/.2f;
 F pore=vn(V(p.x*4,p.y*70,p.z*70));F fein=vn(V(p.x*1.2f,p.y*26,p.z*26));F f=s*.5f+fein*.32f+w*.25f;V c=mix(d,l,clampf(f,0,1));F po=ss(.76f,.9f,pore);c=c*(1-.45f*po);c=c*(.82f+.36f*fbm(p*.45f,3));r*=1+.25f*po;h=-po*.5f+fein*.15f;return c;}
V farbe(const M&m,V t,F&r,F&h){V p=t*m.sk;switch(m.tex){
 case T_HOLZ:return holz(t,m.b,m.a,m.sk,r,h);
 case T_NUSSBAUM:{V c=holz(t,m.b,m.a,m.sk,r,h);F g=fbm(V(p.x*.4f,p.y*1.5f,p.z*1.5f)+V(9,2,4),5);return mix(c,m.b,ss(.5f,.75f,g)*.65f);}
 case T_MARMOR:{V wp(fbm(p*.6f+V(1,2,3),5)-.5f,fbm(p*.6f+V(5,1,2),5)-.5f,fbm(p*.6f+V(2,8,3),5)-.5f);V q=p+wp*2.2f;V k(q.x*.8f+q.y*.45f,q.y*.5f-q.x*.3f,q.z*.8f);F v1=fabsf(fbm(k*.5f+V(3,9,1),4)-.5f),v2=fabsf(fbm(k*1.3f+V(7,2,5),4)-.5f),v3=fabsf(fbm(k*3.1f+V(1,6,8),3)-.5f);
   F dich=ss(.38f,.62f,fbm(p*.33f+V(9,1,4),3));F a=(1-ss(.0f,.012f,v1))*.9f*dich+(1-ss(0,.06f,v1))*.25f*dich+(1-ss(0,.012f,v2))*.42f*dich*dich+(1-ss(0,.014f,v3))*.12f;F wo=ss(.3f,.8f,fbm(p*.4f+wp,4));return mix(mix(m.a,mix(m.a,m.b,.14f),wo),m.b,clampf(a,0,1));}
 case T_LEDER:{F d2;V c(p.x*9+p.y*3.1f,p.z*9+p.y*7.3f,0);F d=zelle(c,d2);F e=ss(0,.35f,d2-d);F g=fbm(p*.8f,4);h=e*.5f;r*=1.12f-.2f*e;return m.a*(.78f+.14f*e+.3f*(g-.3f));}
 case T_STOFF:{F g=fbm(p*1.3f,4),f=vn(p*38);h=f*.3f;return m.a*(.72f+.35f*g+.18f*f);}
 case T_SACK:{F a=sinf(p.x*44+sinf(p.y*3)*.6f),b=sinf(p.y*44+sinf(p.x*4)*.6f);F f=(a*.5f+.5f)*(b*.5f+.5f);h=f*.8f;return m.a*(.62f+.45f*f+.3f*(fbm(p*2,4)-.4f));}
 case T_GEBUERSTET:{F g=vn(V(p.x*1.2f,p.y*60,p.z*60)),k=fbm(p*1.1f,4);r=r*(.75f+.5f*g)+.06f*k;return m.a*(.9f+.12f*g);}
 case T_PAPIER:{F g=fbm(p*1.6f,4),f=vn(p*40);return m.a*(.9f+.12f*g+.03f*f);}
 case T_SEITEN:{F l=vn(V(p.x*.6f,p.y*95,p.z*.6f));h=l*.4f;return m.a*(.62f+.42f*l);}
 case T_KARTE:{F g=fbm(V(p.x,p.y,p.z)*.8f,6);F h1=fabsf(fmodf(g*26,1.f)-.5f);V c=mix(m.a,m.b,ss(.42f,.6f,g)*.5f);F gx=fabsf(p.x*.9f-roundf(p.x*.9f)),gz=fabsf((p.z+p.y)*.9f-roundf((p.z+p.y)*.9f));
   c=c*(1-.28f*(1-ss(.04f,.1f,h1)));if(g<.4f)c=mix(c,hex(0x8fb0ae),.75f);c=c*(1-.3f*(1-ss(.008f,.02f,min(gx,gz))));F rt=fabsf(fbm(p*.5f+V(4,0,7),4)-.5f);c=mix(c,hex(0xa03a22),(1-ss(.004f,.01f,rt))*.8f);return c*(.86f+.25f*vn(p*.8f));}
 case T_LANDKARTE:{F x=t.x*m.sk*1.6f,y=t.y*m.sk;F g=fbm(V(x*2.2f,y*2.2f,m.b.x*9+2),7)-.35f*(fabsf(t.x-.5f)+fabsf(t.y-.5f))+.14f;V see=hex(0xb9c6bd),land=hex(0xe3d3a4);V c=g>.46f?mix(land,hex(0xc9a672),ss(.5f,.72f,g)):mix(see,hex(0x94aaa4),ss(.46f,.2f,g));
   c=c*(1-.6f*(1-ss(.004f,.014f,fabsf(g-.46f))));F d2,d=zelle(V(x*4+fbm(V(x*9,y*9,1),3)*.6f,y*4+fbm(V(x*9,y*9,7),3)*.6f,0),d2);if(g>.46f)c=mix(c,hex(0x8a2a20),(1-ss(.012f,.04f,d2-d))*.75f);
   F gx=fabsf(x*5-roundf(x*5)),gy=fabsf(y*5-roundf(y*5));c=c*(1-.16f*(1-ss(.01f,.025f,min(gx,gy))));F rd=min(min(t.x,1-t.x),min(t.y,1-t.y));if(rd<.03f)c=rd>.016f&&rd<.021f?hex(0x3a2a18):hex(0xe6d9b4);return c*(.85f+.25f*fbm(V(x*3,y*3,5),4));}
 case T_BLAUPAUSE:{V c=m.a;auto ln=[&](F d){c=mix(c,hex(0xdfeaf6),(1-ss(.0018f,.0035f,fabsf(d)))*.85f);};F x=t.x,y=t.y;F gx=fabsf(x*24-roundf(x*24))/24,gy=fabsf(y*16-roundf(y*16))/16;c=mix(c,hex(0x9fc0e6),(1-ss(.0004f,.0016f,min(gx,gy)))*.22f);
   if(y>.2f&&y<.8f){ln(x-.12f);ln(x-.62f);if(x>.12f&&x<.62f){ln(x-.3f);if(y<.5f)ln(x-.45f);}}if(x>.12f&&x<.62f){ln(y-.2f);ln(y-.8f);ln(y-.5f);if(x>.3f)ln(y-.65f);}F rr=sqrtf((x-.79f)*(x-.79f)*2.2f+(y-.55f)*(y-.55f));ln(rr-.17f);ln(rr-.11f);ln(rr-.02f);if(y>.25f&&y<.85f)ln(x-.79f);if(x>.66f&&x<.93f){ln(y-.55f);}
   if(x>.03f&&x<.97f){ln(y-.05f);ln(y-.95f);}if(y>.05f&&y<.95f){ln(x-.03f);ln(x-.97f);}return c;}
 case T_GEMAELDE:{F x=t.x,y=t.y;F b=.42f+.1f*fbm(V(x*5,1,m.b.x*7),5)+.05f*sinf(x*5+m.b.x*3);F b2=.3f+.1f*fbm(V(x*7,4,m.b.x*3),5);V him=mix(hex(0xf2d9a0),hex(0x6f8fa8),ss(.4f,1,y));F wk=ss(.45f,.7f,fbm(V(x*4,y*7,m.b.x+3),5));him=mix(him,hex(0xf5e6c8),wk*.6f);V c=y>b?him:y>b2?mix(hex(0x5f7a6a),hex(0x8aa08a),y*1.6f):mix(hex(0x2c3a22),hex(0x55602f),fbm(V(x*20,y*20,2),4));
   {F fl=.5f+.5f*sinf(y*16+1)*(.26f-y)*1.6f+(.2f-y)*.8f;if(y<.26f&&fabsf(x-fl)<.03f+.5f*(.26f-y))c=mix(hex(0x7f98a0),hex(0xd8c89a),ss(.35f,.65f,fbm(V(x*3,y*40,6),3)));}return c*(.8f+.4f*vn(V(x*90,y*90,3)))*.85f;}
 case T_UHR:{F x=t.x*2-1,y=t.y*2-1,rr=sqrtf(x*x+y*y),a=atan2f(x,y)/(2*PI);F k=fabsf(a*12-roundf(a*12))/12*2*PI*rr,k2=fabsf(a*60-roundf(a*60))/60*2*PI*rr;V c=m.a;if(rr>.7f&&rr<.9f&&k<.035f)c=m.b;if(rr>.84f&&rr<.9f&&k2<.01f)c=m.b;if(rr>.92f&&rr<.945f)c=m.b;
   auto z=[&](F w,F l,F d){F u=x*sinf(w)+y*cosf(w),v=x*cosf(w)-y*sinf(w);if(u>-.1f&&u<l&&fabsf(v)<d*(1-.6f*u/l))c=m.b;};z(m.em.x*0+2*PI*(10.15f/12),.5f,.06f);z(2*PI*.15f,.78f,.045f);if(rr<.07f)c=m.b;return c;}
 case T_INSTR:{F x=t.x*2-1,y=t.y*2-1,rr=sqrtf(x*x+y*y);F a=atan2f(x,y);V c=m.a;F lim=2.1f;if(fabsf(a)<lim){F k=fabsf(a/lim*5-roundf(a/lim*5))/5*lim*rr,k2=fabsf(a/lim*25-roundf(a/lim*25))/25*lim*rr;if(rr>.66f&&rr<.84f&&k<.022f)c=m.b;if(rr>.74f&&rr<.84f&&k2<.01f)c=m.b;if(rr>.86f&&rr<.92f)c=a>1.2f?hex(0xb0241a):a>.2f?hex(0xc79a22):hex(0x2f7a3a);}
   F w=m.sk;F u=x*sinf(w)+y*cosf(w),v=x*cosf(w)-y*sinf(w);if(u>-.2f&&u<.8f&&fabsf(v)<.035f*(1-.7f*max(0.f,u)))c=hex(0xc0281a);if(rr<.09f)c=V(.03f);return c;}
 case T_PUTZ:{F g=fbm(p*1.5f,5);h=fbm(p*6,4)*.6f;return m.a*(.82f+.3f*g);}
 case T_WOLKE:return mix(m.a,m.b,fbm(p,5));
 }return m.a;}
// ---------------------------------------------------------------- BVH
struct Kn{V lo,hi;int l,n;};
static vector<Kn> kn;static vector<int> ord;static vector<Tri> T;static vector<V> ce;
static F ar(V a,V b){V d=b-a;return d.x*d.y+d.y*d.z+d.z*d.x;}
static V vmin(V a,V b){return V(min(a.x,b.x),min(a.y,b.y),min(a.z,b.z));}static V vmax(V a,V b){return V(max(a.x,b.x),max(a.y,b.y),max(a.z,b.z));}
static void bau(int k,int a,int n){V lo(1e9f),hi(-1e9f),cl(1e9f),ch(-1e9f);for(int i=a;i<a+n;i++){const Tri&t=T[ord[i]];V p1=t.p0+t.e1,p2=t.p0+t.e2;lo=vmin(lo,vmin(t.p0,vmin(p1,p2)));hi=vmax(hi,vmax(t.p0,vmax(p1,p2)));cl=vmin(cl,ce[ord[i]]);ch=vmax(ch,ce[ord[i]]);}
 kn[k].lo=lo-V(1e-4f);kn[k].hi=hi+V(1e-4f);kn[k].l=a;kn[k].n=n;if(n<=3)return;F best=1e30f;int ba=-1,bs=0;const int B=16;
 for(int ax=0;ax<3;ax++){auto g=[&](V v){return ax==0?v.x:ax==1?v.y:v.z;};F l=g(cl),w=g(ch)-l;if(w<1e-6f)continue;V bl[B],bh[B];int c[B]={0};for(int i=0;i<B;i++){bl[i]=V(1e9f);bh[i]=V(-1e9f);}
  for(int i=a;i<a+n;i++){int b=min(B-1,(int)((g(ce[ord[i]])-l)/w*B));const Tri&t=T[ord[i]];V p1=t.p0+t.e1,p2=t.p0+t.e2;c[b]++;bl[b]=vmin(bl[b],vmin(t.p0,vmin(p1,p2)));bh[b]=vmax(bh[b],vmax(t.p0,vmax(p1,p2)));}
  F ra[B];int rc[B];V L(1e9f),H(-1e9f);int s=0;for(int i=B-1;i>0;i--){L=vmin(L,bl[i]);H=vmax(H,bh[i]);s+=c[i];ra[i]=ar(L,H);rc[i]=s;}L=V(1e9f);H=V(-1e9f);s=0;for(int i=0;i<B-1;i++){L=vmin(L,bl[i]);H=vmax(H,bh[i]);s+=c[i];if(!s||!rc[i+1])continue;F ko=ar(L,H)*s+ra[i+1]*rc[i+1];if(ko<best){best=ko;ba=ax;bs=i;}}}
 if(ba<0)return;auto g=[&](V v){return ba==0?v.x:ba==1?v.y:v.z;};F l=g(cl),w=g(ch)-l;auto it=std::partition(ord.begin()+a,ord.begin()+a+n,[&](int i){return min(B-1,(int)((g(ce[i])-l)/w*B))<=bs;});int m=it-ord.begin()-a;if(m==0||m==n)return;
 int L=kn.size();kn.push_back(Kn());kn.push_back(Kn());kn[k].l=L;kn[k].n=0;bau(L,a,m);bau(L+1,a+m,n-m);}
struct Tr_{F t;int i;F u,v;};
static bool schnitt(V o,V d,F tmax,Tr_&h,bool irgend){V in(1/(fabsf(d.x)<1e-12f?1e-12f:d.x),1/(fabsf(d.y)<1e-12f?1e-12f:d.y),1/(fabsf(d.z)<1e-12f?1e-12f:d.z));h.t=tmax;h.i=-1;int st[64],sp=0;st[sp++]=0;
 auto box=[&](const Kn&k,F&tn){F a=(k.lo.x-o.x)*in.x,b=(k.hi.x-o.x)*in.x,c=(k.lo.y-o.y)*in.y,e=(k.hi.y-o.y)*in.y,f=(k.lo.z-o.z)*in.z,g=(k.hi.z-o.z)*in.z;tn=max(max(min(a,b),min(c,e)),max(min(f,g),0.f));F tf=min(min(max(a,b),max(c,e)),min(max(f,g),h.t));return tn<=tf;};
 F tn;if(!box(kn[0],tn))return false;while(sp){const Kn&k=kn[st[--sp]];if(k.n){for(int i=k.l;i<k.l+k.n;i++){const Tri&t=T[i];V p=cross(d,t.e2);F det=dot(t.e1,p);if(fabsf(det)<1e-14f)continue;F iv=1/det;V s=o-t.p0;F u=dot(s,p)*iv;if(u<0||u>1)continue;V q=cross(s,t.e1);F v=dot(d,q)*iv;if(v<0||u+v>1)continue;F tt=dot(t.e2,q)*iv;if(tt>1e-4f&&tt<h.t){h.t=tt;h.i=i;h.u=u;h.v=v;if(irgend)return true;}}}
  else{F a,b;bool A=box(kn[k.l],a),B=box(kn[k.l+1],b);if(A&&B){if(a<b){st[sp++]=k.l+1;st[sp++]=k.l;}else{st[sp++]=k.l;st[sp++]=k.l+1;}}else if(A)st[sp++]=k.l;else if(B)st[sp++]=k.l+1;if(sp>60)sp=60;}}
 return h.i>=0;}
static Szene*S;
struct Li{int i;F w;};static vector<Li> li[2];static F lsum[2];static vector<F> cdf[2];static vector<F> lipdf;
static void basis(V n,V&a,V&b){F s=n.z>=0?1:-1,k=-1/(s+n.z),c=n.x*n.y*k;a=V(1+s*n.x*n.x*k,s*c,-s*n.x);b=V(c,s+n.y*n.y*k,-n.y);}
// Schattenstrahl: Klarglas lässt Licht durch (getönt)
static V frei(V o,V d,F dist){V w(1);for(int i=0;i<6;i++){Tr_ h;if(!schnitt(o,d,dist-2e-3f,h,false))return w;const M&m=S->mat[T[h.i].m];if(m.glas<=0)return V(0);w=w*m.a*.95f;o=o+d*(h.t+1e-3f);dist-=h.t+1e-3f;}return V(0);}
struct Fl{V n,al;F a,met,f0,tr;V tcol;};
static F D(F nh,F a){F q=nh*nh*(a*a-1)+1;return a*a/(PI*q*q);}static F G1(F n,F a){return 2*n/(n+sqrtf(a*a+(1-a*a)*n*n));}
static V eval(const Fl&f,V wo,V wi,F&pdf){F no=dot(f.n,wo),ni=dot(f.n,wi);pdf=0;if(no<=0)return V(0);F ps=f.met>0?1:clampf(f.f0+(1-f.f0)*powf(1-no,5),.12f,.9f);if(f.met<=0&&f.f0<=0)ps=0;
 if(ni<=0){if(f.tr<=0)return V(0);pdf=(1-ps)*f.tr*(-ni)/PI;return f.tcol*(f.tr*(-ni)/PI);}
 V r(0);if(ps>0){V h=norm(wo+wi);F nh=dot(f.n,h),vh=dot(wo,h);F d=D(nh,f.a);V fr=f.met>0?f.al+(V(1)-f.al)*powf(1-vh,5):V(f.f0+(1-f.f0)*powf(1-vh,5));r+=fr*(d*G1(no,f.a)*G1(ni,f.a)/(4*no));pdf+=ps*d*nh/(4*vh+1e-6f);}
 if(f.met<=0){F fr=f.f0>0?f.f0+(1-f.f0)*powf(1-no,5):0;r+=f.al*((1-fr)*(1-f.tr)*ni/PI);pdf+=(1-ps)*(1-f.tr)*ni/PI;}return r;}
static bool ziehe(const Fl&f,V wo,Rng&g,V&wi){F no=dot(f.n,wo);F ps=f.met>0?1:clampf(f.f0+(1-f.f0)*powf(1-no,5),.12f,.9f);if(f.met<=0&&f.f0<=0)ps=0;V a,b;basis(f.n,a,b);F u=g(),v=g();
 if(g()<ps){F ct=sqrtf((1-u)/(1+(f.a*f.a-1)*u)),s=sqrtf(max(0.f,1-ct*ct)),ph=2*PI*v;V h=a*(s*cosf(ph))+b*(s*sinf(ph))+f.n*ct;wi=h*(2*dot(wo,h))-wo;return dot(wi,f.n)>0;}
 F s=sqrtf(u),ph=2*PI*v;V l=a*(s*cosf(ph))+b*(s*sinf(ph));F c=sqrtf(1-u);wi=g()<f.tr?l-f.n*c:l+f.n*c;return true;}
struct Px{V c[2];V al,n;F z;};
static V umg(V d){return mix(S->env0,S->env1,d.y*.5f+.5f);}
static void pfad(V o,V d,Rng&g,Px&px,bool erst){V th(1);F pdfv=-1;for(int b=0;b<7;b++){Tr_ h;if(!schnitt(o,d,1e9f,h,false)){px.c[0]+=th*umg(d);if(b==0){px.al+=V(1);px.z+=60;}return;}
  const Tri&t=T[h.i];const M&m=S->mat[t.m];V p=o+d*h.t;F w=1-h.u-h.v;V ng=norm(cross(t.e1,t.e2)),ns=norm(t.n0*w+t.n1*h.u+t.n2*h.v);bool hinten=dot(ng,d)>0;if(hinten){ng=-ng;ns=-ns;}V tc=t.t0*w+t.t1*h.u+t.t2*h.v;
  if(maxc(m.em)>0&&m.tex!=T_UHR){F gew=1;if(pdfv>0&&lipdf[h.i]>0){F c=fabsf(dot(ng,d));F pl=lipdf[h.i]*h.t*h.t/max(c,1e-5f);gew=pdfv*pdfv/(pdfv*pdfv+pl*pl);}V e=th*m.em*gew;if(b>0){F q=maxc(e);if(q>5)e=e*(5/q);}px.c[m.grp]+=e;if(b==0){px.al+=V(1);px.n+=ns;px.z+=h.t;}return;}
  if(m.glas>0){if(b==0){px.al+=V(1);px.n+=ns;px.z+=h.t;}F c=-dot(d,ns);c=max(c,0.f);F fr=.04f+.96f*powf(1-c,5);if(g()<fr){d=norm(d+ns*(2*c));o=p+ng*1e-3f;}else{th=th*m.a;o=p-ng*1e-3f;}pdfv=-1;continue;}
  F r=m.r,hh=0;Fl f;f.al=farbe(m,tc,r,hh);if(m.innen.x>=0&&hinten)f.al=m.innen;
  if(m.bump>0){V a,bb;basis(ns,a,bb);F e=.012f;/* Relief über Verschiebung der Texturkoordinate */F r2=r,hx,hy;V dp1=t.t1-t.t0,dp2=t.t2-t.t0;V e1=t.e1,e2=t.e2;F l1=len(e1),l2=len(e2);V ux=e1/l1,uy=e2/l2;hx=hy=0;farbe(m,tc+dp1*(e/l1),r2,hx);r2=r;farbe(m,tc+dp2*(e/l2),r2,hy);V gr=ux*((hx-hh)/e)+uy*((hy-hh)/e);V nn=norm(ns-(gr-ns*dot(gr,ns))*(m.bump*.02f));if(dot(nn,d)<-.02f)ns=nn;}
  if(dot(ns,d)>-1e-3f){ns=norm(ns-d*(dot(ns,d)+.01f));}
  f.n=ns;f.a=max(b>0?.16f:.025f,r*r);f.met=m.met;f.f0=m.met>0?0:.045f*m.coat;f.tr=m.trans;f.tcol=m.trans>0?m.a*.6f:V(0);
  if(b==0){px.al+=m.met>0?V(1):f.al;px.n+=ns;px.z+=h.t;}
  V wo=-d;
  for(int k=0;k<2;k++)if(!li[k].empty()){F u=g()*lsum[k];int i=std::lower_bound(cdf[k].begin(),cdf[k].end(),u)-cdf[k].begin();i=min(i,(int)li[k].size()-1);const Tri&l=T[li[k][i].i];F a=sqrtf(g()),bb=g();V q=l.p0+l.e1*(a*(1-bb))+l.e2*(a*bb);V wi=q-p;F dd=len(wi);wi=wi/dd;V ln=cross(l.e1,l.e2);F A=len(ln)*.5f;ln=ln/(2*A);F cl=fabsf(dot(ln,wi));F pl=lipdf[li[k][i].i]*dd*dd/max(cl,1e-5f);F pb;V e=eval(f,wo,wi,pb);if(maxc(e)>0&&cl>1e-4f){V vis=frei(p+(dot(wi,ng)>0?ng:-ng)*1e-3f,wi,dd);if(maxc(vis)>0){F gew=pl*pl/(pl*pl+pb*pb);V c=th*e*vis*S->mat[l.m].em*(gew/pl);F q2=maxc(c);F gr=b==0?30:3;if(q2>gr)c=c*(gr/q2);px.c[k]+=c;}}}
  V wi;if(!ziehe(f,wo,g,wi))return;F pb;V e=eval(f,wo,wi,pb);if(pb<1e-8f)return;th=th*e/pb;pdfv=pb;o=p+(dot(wi,ng)>0?ng:-ng)*1e-3f;d=wi;
  if(b>1){F q=min(.95f,maxc(th));if(g()>q)return;th=th/q;}}}
static V ton(V c){auto f=[](F x){x=max(0.f,x);F a=2.51f,b=.03f,k=2.43f,d=.59f,e=.14f;return clampf(x*(a*x+b)/(x*(k*x+d)+e),0,1);};V r(f(c.x*.72f+c.y*.03f),f(c.y*.74f),f(c.z*.71f+c.y*.02f));auto g=[](F x){return x<=.0031308f?12.92f*x:1.055f*powf(x,1/2.4f)-.055f;};return V(g(r.x),g(r.y),g(r.z));}
static void schreib(const std::string&n,const vector<V>&b,int W,int H){FILE*f=fopen(n.c_str(),"wb");fprintf(f,"P6\n%d %d\n255\n",W,H);for(int i=0;i<W*H;i++){V c=ton(b[i]);F dz=((i*7919u)%251)/251.f-.5f;unsigned char p[3]={(unsigned char)clampf(c.x*255+dz+.5f,0,255),(unsigned char)clampf(c.y*255+dz+.5f,0,255),(unsigned char)clampf(c.z*255+dz+.5f,0,255)};fwrite(p,1,3,f);}fclose(f);}
void rendern(Szene&s,const char*aus,int W,int H,int spp){S=&s;vector<Tri> alt=s.t;ord.resize(alt.size());ce.resize(alt.size());T=alt;for(size_t i=0;i<alt.size();i++){ord[i]=i;ce[i]=T[i].p0+(T[i].e1+T[i].e2)/3;}kn.clear();kn.reserve(alt.size()*2+2);kn.push_back(Kn());bau(0,0,alt.size());vector<Tri> nt(alt.size());for(size_t i=0;i<alt.size();i++)nt[i]=alt[ord[i]];T=nt;
 lipdf.assign(T.size(),0);for(int k=0;k<2;k++){li[k].clear();cdf[k].clear();lsum[k]=0;}for(size_t i=0;i<T.size();i++){const M&m=s.mat[T[i].m];if(maxc(m.em)>0&&m.tex!=T_UHR){F w=len(cross(T[i].e1,T[i].e2))*.5f*lum(m.em);li[m.grp].push_back({(int)i,w});lsum[m.grp]+=w;cdf[m.grp].push_back(lsum[m.grp]);}}
 for(int k=0;k<2;k++)for(auto&l:li[k])lipdf[l.i]=l.w/lsum[k]/(len(cross(T[l.i].e1,T[l.i].e2))*.5f);
 V fw=norm(s.ziel-s.kam),rt=norm(cross(fw,V(0,1,0))),up=cross(rt,fw);F dist=s.fokus,hw=s.breite/2*s.fokus/len(s.ziel-s.kam),hh=hw*H/W;
 vector<Px> P(W*H);std::atomic<int> zeile(0);int nt_=std::thread::hardware_concurrency();const char*tn=getenv("KERNE");if(tn)nt_=atoi(tn);vector<std::thread> th;
 for(int k=0;k<nt_;k++)th.emplace_back([&]{for(;;){int y=zeile++;if(y>=H)break;for(int x=0;x<W;x++){Px q;memset((void*)&q,0,sizeof q);Rng g;g.s=(x*73856093u)^(y*19349663u)^0x9E3779B9u;g.s|=1;for(int i=0;i<8;i++)g();int n=sqrtf(spp);for(int i=0;i<n*n;i++){F jx=(i%n+g())/n,jy=(i/n+g())/n;V z=s.kam+fw*dist+rt*(hw*(2*(x+jx)/W-1))+up*(hh*(1-2*(y+jy)/H));F a=2*PI*g(),rr=s.blende*sqrtf(g());V o=s.kam+rt*(rr*cosf(a))+up*(rr*sinf(a));Px e;memset((void*)&e,0,sizeof e);pfad(o,norm(z-o),g,e,true);
   for(int c=0;c<2;c++){F m=maxc(e.c[c]);if(!(m==m))e.c[c]=V(0);else if(m>30)e.c[c]=e.c[c]*(30/m);q.c[c]+=e.c[c];}q.al+=e.al;q.n+=e.n;q.z+=e.z;}
  F k2=1.f/(n*n);q.c[0]=q.c[0]*k2;q.c[1]=q.c[1]*k2;q.al=q.al*k2;q.n=q.n*k2;q.z*=k2;P[y*W+x]=q;}}});for(auto&t:th)t.join();
 // Entrauschen: à-trous, geführt von Albedo, Normale, Tiefe
 for(int c=0;c<2;c++){vector<V> a(W*H),b(W*H);for(int i=0;i<W*H;i++){V al=P[i].al+V(.02f);a[i]=V(P[i].c[c].x/al.x,P[i].c[c].y/al.y,P[i].c[c].z/al.z);}F sc=.55f;
  for(int it=0;it<4;it++){int st=1<<it;F kk[3]={.375f,.25f,.0625f};std::atomic<int> zl(0);vector<std::thread> t2;for(int k=0;k<nt_;k++)t2.emplace_back([&]{for(;;){int y=zl++;if(y>=H)break;for(int x=0;x<W;x++){int i=y*W+x;V su(0);F sw=0;F L=lum(a[i]);for(int dy=-2;dy<=2;dy++)for(int dx=-2;dx<=2;dx++){int X=x+dx*st,Y=y+dy*st;if(X<0||Y<0||X>=W||Y>=H)continue;int j=Y*W+X;F w=kk[abs(dx)]*kk[abs(dy)];V dn=P[i].n-P[j].n,da=P[i].al-P[j].al;F dz=fabsf(P[i].z-P[j].z);w*=expf(-dot(dn,dn)*40-dot(da,da)*60-dz*1.2f-fabsf(L-lum(a[j]))/(sc*(L+.04f)));su+=a[j]*w;sw+=w;}b[i]=su/sw;}}});for(auto&t:t2)t.join();std::swap(a,b);sc*=.55f;}
  for(int i=0;i<W*H;i++)P[i].c[c]=a[i]*(P[i].al+V(.02f));}
 for(int v=0;v<2;v++){vector<V> b(W*H);for(int i=0;i<W*H;i++)b[i]=v?P[i].c[0]*s.belA*s.tonA+P[i].c[1]*s.lampA:P[i].c[0]*s.belT+P[i].c[1]*s.lampT;
  // Lichthof um helle Stellen
  vector<V> g(W*H),t(W*H);int R=W/60;for(int i=0;i<W*H;i++){F l=lum(b[i]);g[i]=b[i]*(l>1.2f?min(1.f,(l-1.2f)/l):0);if(l>6)g[i]=g[i]*(6/l);}
  vector<F> ke(R+1);F sm=0;for(int i=0;i<=R;i++){ke[i]=expf(-4.f*i*i/(R*R));sm+=ke[i]*(i?2:1);}for(auto&k:ke)k/=sm;
  for(int p=0;p<2;p++){for(int y=0;y<H;y++)for(int x=0;x<W;x++){V q(0);for(int k=-R;k<=R;k++){int X=p?x:clampf(x+k,0,W-1),Y=p?clampf(y+k,0,H-1):y;q+=g[Y*W+X]*ke[abs(k)];}t[y*W+x]=q;}std::swap(g,t);}
  for(int i=0;i<W*H;i++)b[i]+=g[i]*.45f;schreib(std::string(aus)+(v?"_abend.ppm":"_tag.ppm"),b,W,H);}
 fprintf(stderr,"%s: %zu Dreiecke fertig\n",aus,T.size());}

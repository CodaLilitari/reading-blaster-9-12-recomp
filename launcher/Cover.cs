// Drawn from geometry. The launcher needs no disc pictures, fonts or icons.
using System;
using System.Globalization;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace Workshop {
internal sealed class Cover : FrameworkElement {
    readonly Edition book;
    readonly string dusk, far, mid, near, lit, light = "#FFE4A0";
    DrawingContext d;
    public Cover(Edition e) {
        book = e;
        string[] color = (e.key == "pa" ? "#399A90 #347570 #185451 #0B3134 #FFD476"
            : e.key == "rb" ? "#9674CA #635196 #403470 #201C43 #FFC97B"
            : e.key == "voc" ? "#459ABB #346B99 #244879 #11294C #F7C77F"
            : "#D87862 #AD4F54 #78324B #391B34 #F4C68F").Split(' ');
        dusk = color[0]; far = color[1]; mid = color[2]; near = color[3]; lit = color[4];
    }
    static Color C(string s) { return (Color)ColorConverter.ConvertFromString(s); }
    static Brush B(string s) { return s == null ? null : new SolidColorBrush(C(s)); }
    void Box(double x, double y, double w, double h, string fill) {
        d.DrawRectangle(B(fill), null, new Rect(x,y,w,h));
    }
    void Dot(double x, double y, double r, string fill) {
        d.DrawEllipse(B(fill), null, new Point(x,y), r,r);
    }
    void Shape(string path, string fill, string stroke = null, double width = 1) {
        d.DrawGeometry(B(fill), stroke == null ? null : new Pen(B(stroke),width), Geometry.Parse(path));
    }
    void Line(double x,double y,double a,double b,string color,double w = 1) {
        d.DrawLine(new Pen(B(color),w), new Point(x,y),new Point(a,b));
    }
    void Move(double x,double y,double scale,double degrees) {
        var t = new TransformGroup();
        t.Children.Add(new ScaleTransform(scale,scale));
        t.Children.Add(new RotateTransform(degrees));
        t.Children.Add(new TranslateTransform(x,y));
        d.PushTransform(t);
    }
    void Star(double x, double y, double s) {
        Move(x,y,s,0);
        Shape("M0,-7 L1.5,-1.7 6,0 1.5,1.7 0,7 -1.5,1.7 -6,0 -1.5,-1.7Z",light);
        d.Pop();
    }
    void Pines(double y, int seed, string color) {
        var rng = new Random(seed);
        for (int x=-20; x<335; x+=rng.Next(10,24)) {
            double h = rng.Next(26,106);
            Move(x,y + rng.Next(0,35),h/100,0);
            Shape("M-3,2 L-3,-21 -26,-13 -12,-44 -21,-38 -9,-64 -14,-60 0,-100 14,-60 9,-64 21,-38 12,-44 26,-13 3,-21 3,2Z",color);
            d.Pop();
        }
    }
    void Window(double x,double y,bool round) {
        Move(x,y,1,0);
        Shape(round ? "M0,17 L0,5 A5,5 0 0 1 10,5 V17Z" : "M0,17 V0 H10 V17Z",lit);
        Box(4,0,1.6,17,near); Box(0,6,10,1.5,near); Box(-2,17,14,2,far);
        d.Pop();
    }
    void House(bool reading) {
        double x = reading ? 121 : 211;
        double y = reading ? 286 : 279;
        for (int i=4; i>0; --i) Dot(x,y,62+i*12,"#10FFE1B2");
        Dot(x,y,62,"#FFE0A0");
        Dot(x-18,y-20,11,"#18B97C58"); Dot(x+23,y+9,16,"#14B97C58");
        Shape("M-1,279 Q22,281 35,272 Q42,246 63,265 Q78,260 91,278 L153,281 Q110,289 0,287Z","#45436980");
        Shape("M170,317 Q212,310 227,299 Q245,287 260,305 Q299,299 313,314 L315,321Z",far);
        Shape("M-5,375 Q34,336 101,363 T320,344 L325,570 H-9Z",far);
        Pines(432,345,mid);
        Shape("M-3,423 Q120,385 176,414 T320,397 V570 H-3Z",mid);
        if (reading) { d.PushTransform(new MatrixTransform(-1,0,0,1,316,0)); }
        // Windowed tower, crooked roofline, and lit path to the door.
        Shape("M44,432 L47,350 39,351 85,296 145,308 173,344 161,345 166,433Z",near);
        Shape("M109,402 L108,306 96,311 136,237 173,303 163,301 172,400Z",near);
        Shape("M108,306 L135,260 163,301 138,289Z",mid);
        Box(133,222,2,27,near); Shape("M135,221 Q144,214 162,223 L148,230 135,230Z",lit);
        Shape("M151,421 L156,347 146,350 179,297 211,349 205,349 211,427Z",near);
        Shape("M56,353 L84,322 104,348 102,424 56,429Z",mid);
        Shape("M115,428 V376 Q130,354 145,376 V428Z",lit);
        Shape("M118,428 V379 Q126,369 134,372 L134,426Z",far);
        Dot(129,399,1.7,light); Dot(130,328,11,mid); Dot(130,328,8,light);
        Line(130,320,130,336,near,2); Line(122,328,138,328,near,2);
        Window(67,360,true); Window(84,360,true); Window(72,390,false);
        Window(171,351,true); Window(187,351,true); Window(176,386,false);
        Shape("M-5,441 Q70,407 154,421 T314,421 V569 H-5Z",near);
        Shape("M117,418 L143,418 C95,448 254,435 207,484 Q193,506 116,515 L56,515 C89,487 210,480 166,459 Q67,439 117,418Z",far);
        Shape("M122,418 L133,418 Q110,431 159,440 Q94,432 122,418Z",lit);
        for (int i=0;i<5;++i) Line(114-i*2,420+i*3,146+i*2,420+i*3,mid,1.25);
        // Tall silhouettes frame the hill.
        Shape("M-5,511 L-5,302 17,393 9,333 18,356 40,295 28,350 55,330 27,367 34,453 64,504Z",near);
        Shape("M318,511 L319,315 290,380 281,332 272,311 272,348 256,330 277,375 270,435 246,411 264,458 231,517Z",near);
        for (int i=0;i<9;++i) Dot(24+i*27,463+Math.Sin(i*7)*19,1.5,lit);
        if (reading) d.Pop();
        Move(reading ? 226 : 53,249,0.85,-14);
        Shape("M-19,-5 Q-7,-6 0,2 Q9,-4 19,0 Q9,2 0,8 Q-7,0 -19,-5Z",near);
        d.Pop();
        Dot(37,417,4,light); Dot(43,417,4,light); Dot(38,417,2,near); Dot(44,417,2,near);
    }
    void Planet(double x,double y,double scale,bool ring) {
        Move(x,y,scale,-20);
        if (ring) d.DrawEllipse(null,new Pen(B(light),3),new Point(0,0),69,12);
        Dot(0,0,40,lit);
        Shape("M-40,-3 A40,40 0 0 0 39,7 Q2,17 -40,-3",far);
        Shape("M-31,-25 Q1,-12 39,-7 Q9,-5 -36,-16Z",mid);
        if (ring) Shape("M-69,0 A69,12 0 0 0 69,0",null,light,4);
        d.Pop();
    }
    void Vocabulary() {
        Planet(197,290,1.16,true);
        Planet(53,316,0.36,false);
        for (int i=0;i<5;++i) {
            Move(65+39*i,352-Math.Sin(i*1.3)*29,1,i*12-30);
            d.DrawRoundedRectangle(B(i%2==1?far:near),new Pen(B(light),1.3),new Rect(-14,-15,28,30),4,4);
            string[] letters={"W","O","R","D","S"};
            d.DrawText(new FormattedText(letters[i],CultureInfo.InvariantCulture,FlowDirection.LeftToRight,
                new Typeface("Georgia"),18,B(light),VisualTreeHelper.GetDpi(this).PixelsPerDip),new Point(-8,-11));
            d.Pop();
        }
        Shape("M-3,444 C68,418 240,426 320,407 L320,573 H-5Z",mid);
        Shape("M-2,469 Q127,432 311,451 V573 H-2Z",near);
        Shape("M33,429 L35,462 137,495 Q152,510 171,496 L277,462 280,432 161,460Z",far);
        Shape("M48,390 Q102,381 154,421 Q206,380 263,387 L274,449 Q219,453 154,482 Q90,457 35,450Z",light);
        Shape("M154,421 Q104,403 48,390 L35,450 Q93,456 154,482Z",lit);
        Shape("M154,421 L154,484",null,near,2);
        for(int i=0;i<4;i++) {
            Line(59,405+i*9,134,428+i*10,mid,1.7);
            Line(173,428+i*10,243,405+i*9,mid,1.7);
        }
        Shape("M205,452 L223,447 227,496 216,488 210,502Z",dusk);
        Star(72,272,1.4); Star(171,375,0.9);
    }
    void Algebra() {
        Dot(156,352,129,"#16FFEAB2"); Dot(156,352,102,"#18FFEAB2");
        for (int i=0;i<13;i++) {
            Line(21+i*22,225,21+i*22,479,"#36FFE9AD",1);
            Line(19,231+i*20,287,231+i*20,"#36FFE9AD",1);
        }
        Line(17,391,286,391,light,2); Line(153,486,153,211,light,2);
        Shape("M147,220 L153,207 159,220Z M278,385 L292,391 278,397Z",light);
        Shape("M46,233 Q153,648 260,233",null,"#FFD881",5);
        Shape("M31,421 L269,253",null,near,5);
        Shape("M31,414 L269,246",null,"#91E8D3",3);
        foreach(var pt in new[]{new Point(70,386),new Point(153,330),new Point(236,269)}) {
            Dot(pt.X,pt.Y,8,near); Dot(pt.X,pt.Y,4,light);
        }
        Shape("M-3,466 Q53,445 129,483 Q186,508 312,451 V569 H-3Z",mid);
        Shape("M-3,505 Q50,470 123,505 Q209,524 310,467 V569 H-3Z",near);
        Move(117,359,1.05,-18);
        Shape("M0,0 L-53,127 -46,133 2,39 50,136 55,126 8,0Z",near);
        Shape("M1,0 L-51,121 -43,124 4,27 47,125 53,118 6,0Z",lit);
        Shape("M1,0 L4,-23 10,-22 11,1Z",light);
        Dot(5,4,15,near); Dot(5,4,11,light); Dot(5,4,5,mid);
        Line(-28,78,37,78,near,5);
        Box(-4,70,15,15,light);
        d.Pop();
        Star(67,270,1.3); Star(196,228,0.9);
    }
    protected override void OnRender(DrawingContext g) {
        d = g;
        var sky = new LinearGradientBrush();
        sky.StartPoint = new Point(0,0); sky.EndPoint = new Point(0,1);
        sky.GradientStops.Add(new GradientStop(C(book.baseColor),0.13));
        sky.GradientStops.Add(new GradientStop(C(dusk),0.73));
        sky.GradientStops.Add(new GradientStop(C(near),1));
        d.DrawRectangle(sky,null,new Rect(0,0,309,568));
        var r = new Random(17);
        for (int i=0;i<115;i++) Dot(r.Next(10,300),r.Next(190,469),0.25+r.NextDouble(), "#BFFFE9C2");
        Star(274,206,0.85); Star(42,217,0.62); Star(96,291,0.65);
        if(book.key=="voc") Vocabulary();
        else if(book.key=="alg") Algebra();
        else House(book.key=="rb");
        Box(0,515,309,53,near);
        Line(26,515,283,515,"#38FFE7B6");
        d = null;
    }
}
}

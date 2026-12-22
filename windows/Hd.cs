using System;
using System.IO;
using System.IO.Compression;
using System.Text;
using System.Collections.Generic;

// The signed Q6 colour transform is shared with Hd.java. Keep pixel tests in sync.
internal static class Hd
{
    internal const string DirectoryName="FE9-Rekindled-HD";
    internal sealed record Pixels(int W,int H,int[] Data);
    internal interface IFiles
    {
        Pixels Load(string key,int width,int height);
        bool Exists(string key);
        void Save(string key,Pixels image);
    }
    internal static bool Valid(int width,int height,int w,int h)
        =>width>=2*w && width<=4*w && width%w==0 && height==h*(width/w);
    static int clamp(int v){return v<0?0:v>255?255:v;}
    static int limit(int v,int n){return v<0?0:v>=n?n-1:v;}
    static int signed(byte[] p,int i){return (p[i]&255)-((p[i]&128)<<1);}
    static int value(byte[] p,int i,int c) {
        if(c==3)return p[i+9]&255;
        return signed(p,i+3+c*2)*256+(p[i+4+c*2]&255);
    }
    // Interpolate the native colour transform at texel centres. Read the
    // luminance and alpha at full donor resolution, including transparent edges.
    static void adjust(int[] pixels,int pitch,int start,int dest,int w,int h,
                       int scale,byte[] p,int offset,bool icon) {
        int d=2*scale, area=d*d, step=icon?10:9;
        for(int y=0;y<h*scale;y++){
            int py=y*2+1-scale+d, iy=py/d-1, fy=py%d;
            int top=limit(iy,h)*w, bottom=limit(iy+1,h)*w;
            for(int x=0;x<w*scale;x++){
                int px=x*2+1-scale+d, ix=px/d-1, fx=px%d;
                int l=limit(ix,w), r=limit(ix+1,w);
                int a=offset+(top+l)*step,b=offset+(top+r)*step;
                int e=offset+(bottom+l)*step,f=offset+(bottom+r)*step;
                int wa=(d-fy)*(d-fx),wb=(d-fy)*fx,we=fy*(d-fx),wf=fy*fx;
                int color=pixels[start+y*pitch+x],result=color&(-1<<24);
                int light=Math.Max((color>>16)&255,Math.Max((color>>8)&255,color&255));
                int weight=icon?(wa*value(p,a,3)+wb*value(p,b,3)+we*value(p,e,3)+wf*value(p,f,3)+area/2)/area:255;
                for(int c=0;c<3;c++){
                    int gain=wa*signed(p,a+c)+wb*signed(p,b+c)+we*signed(p,e+c)+wf*signed(p,f+c);
                    int bias=wa*value(p,a,c)+wb*value(p,b,c)+we*value(p,e,c)+wf*value(p,f,c);
                    int channel=clamp((64*bias+light*gain+32*area)/(64*area));
                    int shift=16-8*c;
                    result|=((channel*weight+((color>>shift)&255)*(255-weight)+127)/255)<<shift;
                }
                pixels[dest+y*pitch+x]=result;
            }
        }
    }
    static Pixels Render(IFiles files,string op,string src,int w,int h,byte[] data)
    {
        if(op is "draw" or "solid"){
            int[] pixels=new int[16*w*h];
            for(int i=0;i<pixels.Length;i++)
                pixels[i]=System.Buffers.Binary.BinaryPrimitives.ReadInt32BigEndian(data.AsSpan(op=="solid"?0:i*4));
            return new(w*4,h*4,pixels);
        }
        if(op=="pair"){
            var keys=src.Split(',');
            Pixels a=files.Load(keys[0],w/2,h), b=files.Load(keys[1],w/2,h);
            if(a==null || b==null || a.W!=b.W || a.H!=b.H)return null;
            int[] pixels=new int[a.W*a.H*2];
            for(int y=0;y<a.H;y++){
                Array.Copy(a.Data,y*a.W,pixels,2*y*a.W,a.W);
                Array.Copy(b.Data,y*b.W,pixels,(2*y+1)*a.W,a.W);
            }
            return new(2*a.W,a.H,pixels);
        }
        Pixels img=files.Load(src,w,h);
        if(img==null)return null;
        int scale=img.W/w;
        if(op=="skills"){
            int s=32*scale;
            for(int y=2*s;y<3*s;y++)for(int x=30*s;x<32*s;x++)
                if((img.Data[y*img.W+x]>>>24)!=0)return null;
            adjust(img.Data,img.W,31*s,(2*img.W+30)*s,32,32,scale,data,0,true);
            adjust(img.Data,img.W,15*s,(2*img.W+31)*s,32,32,scale,data,10240,true);
        }else if(op=="tone")adjust(img.Data,img.W,0,0,w,h,scale,data,0,false);
        else throw new InvalidDataException("未知高清操作。");
        return img;
    }
    internal static string Run(Stream archive,IFiles files)
    {
        using var input=new BufferedStream(new GZipStream(archive,CompressionMode.Decompress));
        int made=0,existing=0,missing=0;
        var extra=new Dictionary<string,Pixels>();
        for(int i=0;i<66;i++){
            var line=new StringBuilder();
            int c;
            while((c=input.ReadByte())!=10){
                if(c<0)throw new EndOfStreamException();
                line.Append((char)c);
            }
            var fields=line.ToString().Split(' ');
            string key=fields[0],src=fields[1];
            byte[] data=new byte[int.Parse(fields[5])];
            input.ReadExactly(data);
            if(files.Exists(key)){existing++;continue;}
            Pixels image=Render(files,fields[2],src,int.Parse(fields[3]),int.Parse(fields[4]),data);
            if(image==null){missing++;continue;}
            if(src=="-")extra.Add(key,image);
            else{files.Save(key,image);made++;}
        }
        if(input.ReadByte()!=-1)throw new InvalidDataException("高清参数不完整。");
        if(made>0)foreach(var pair in extra){files.Save(pair.Key,pair.Value);made++;}
        else missing+=extra.Count;
        return $"新增 {made} 张，已有 {existing} 张，未匹配 {missing} 张。"+
            (made>0?"请开启 Dolphin 自定义纹理，冷启动游戏。":"未改动纹理。");
    }
}

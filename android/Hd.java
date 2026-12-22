package org.fe9rekindled.installer;

import java.io.*;
import java.util.*;
import java.util.zip.GZIPInputStream;

/** Offline Full-only add-on. An ambiguous key never wins by directory order. */
final class Hd {
    static final String DIR="FE9-Rekindled-HD";
    static final class Pixels {
        final int w,h;
        final int[] data;
        Pixels(int width,int height){w=width;h=height;data=new int[w*h];}
    }
    interface Files {
        // Return null for missing, ambiguous, unreadable or incompatible input.
        Pixels load(String key,int w,int h)throws IOException;
        boolean exists(String key);
        void save(String key,Pixels image)throws IOException;
    }
    static boolean valid(int width,int height,int w,int h) {
        return width>=2*w && width<=4*w && width%w==0 && height==h*(width/w);
    }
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
                       int scale,byte[] p,int offset,boolean icon) {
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
                int color=pixels[start+y*pitch+x],out=color&0xff000000;
                int light=Math.max((color>>16)&255,Math.max((color>>8)&255,color&255));
                int weight=icon?(wa*value(p,a,3)+wb*value(p,b,3)+we*value(p,e,3)+wf*value(p,f,3)+area/2)/area:255;
                for(int c=0;c<3;c++){
                    int gain=wa*signed(p,a+c)+wb*signed(p,b+c)+we*signed(p,e+c)+wf*signed(p,f+c);
                    int bias=wa*value(p,a,c)+wb*value(p,b,c)+we*value(p,e,c)+wf*value(p,f,c);
                    int channel=clamp((64*bias+light*gain+32*area)/(64*area));
                    int shift=16-8*c;
                    out|=((channel*weight+((color>>shift)&255)*(255-weight)+127)/255)<<shift;
                }
                pixels[dest+y*pitch+x]=out;
            }
        }
    }
    static Pixels render(Files files,String op,String src,int w,int h,byte[] data)throws IOException{
        if(op.equals("draw")||op.equals("solid")){
            Pixels out=new Pixels(w*4,h*4);
            DataInputStream in=new DataInputStream(new ByteArrayInputStream(data));
            if(op.equals("solid"))Arrays.fill(out.data,in.readInt());
            else for(int i=0;i<out.data.length;i++)out.data[i]=in.readInt();
            return out;
        }
        if(op.equals("pair")){
            String[] sources=src.split(",");
            Pixels a=files.load(sources[0],w/2,h),b=files.load(sources[1],w/2,h);
            if(a==null||b==null||a.w!=b.w||a.h!=b.h)return null;
            Pixels out=new Pixels(2*a.w,a.h);
            for(int y=0;y<a.h;y++){
                System.arraycopy(a.data,y*a.w,out.data,y*out.w,a.w);
                System.arraycopy(b.data,y*b.w,out.data,y*out.w+a.w,b.w);
            }
            return out;
        }
        Pixels img=files.load(src,w,h);
        if(img==null)return null;
        int scale=img.w/w;
        if(op.equals("skills")){
            int s=32*scale;
            // Do not repurpose slots claimed by a different atlas layout.
            for(int y=2*s;y<3*s;y++)for(int x=30*s;x<32*s;x++)
                if((img.data[y*img.w+x]>>>24)!=0)return null;
            adjust(img.data,img.w,31*s,(2*img.w+30)*s,32,32,scale,data,0,true);
            adjust(img.data,img.w,15*s,(2*img.w+31)*s,32,32,scale,data,10240,true);
        }else if(op.equals("tone"))adjust(img.data,img.w,0,0,w,h,scale,data,0,false);
        else throw new IOException("未知高清操作。");
        return img;
    }
    static String run(InputStream archive,Files files)throws IOException{
        int made=0,existing=0,missing=0,matched=0;
        // Only publish procedural layers when this is actually a compatible pack.
        Map<String,Pixels> extra=new LinkedHashMap<>();
        try(DataInputStream in=new DataInputStream(new BufferedInputStream(new GZIPInputStream(archive)))){
            for(int i=0;i<66;i++){
                StringBuilder line=new StringBuilder();
                int c;
                while((c=in.readUnsignedByte())!=10)line.append((char)c);
                String[] fields=line.toString().split(" ");
                String key=fields[0],src=fields[1];
                byte[] p=new byte[Integer.parseInt(fields[5])];
                in.readFully(p);
                if(files.exists(key)){existing++;continue;}
                Pixels result=render(files,fields[2],src,Integer.parseInt(fields[3]),Integer.parseInt(fields[4]),p);
                if(result==null){missing++;continue;}
                if(src.equals("-"))extra.put(key,result);
                else {files.save(key,result);made++;matched++;}
            }
            if(in.read()!=-1)throw new IOException("高清参数不完整。");
        }
        if(matched>0)for(Map.Entry<String,Pixels> row:extra.entrySet()){
            files.save(row.getKey(),row.getValue());made++;
        }
        else missing+=extra.size();
        return "新增 "+made+" 张，已有 "+existing+" 张，未匹配 "+missing+" 张。"+
            (made>0?"请开启 Dolphin 自定义纹理，冷启动游戏。":"未改动纹理。");
    }
}

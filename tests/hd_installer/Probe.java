package org.fe9rekindled.installer;

import java.io.*;
import java.security.MessageDigest;

final class Probe implements Hd.Files {
    final int scale;
    int count;
    final MessageDigest sha;
    Probe(int scale)throws Exception{
        this.scale=scale;
        sha=MessageDigest.getInstance("SHA-256");
    }
    public Hd.Pixels load(String key,int w,int h){
        if(scale==0)return null;
        int s=Math.abs(scale);
        boolean atlas=w==1024;
        Hd.Pixels image=new Hd.Pixels(w*s,h*s);
        for(int i=0;i<image.data.length;i++)image.data[i]=i*123457;
        if(atlas&&scale>0)
            for(int y=64*s;y<h*s;y++)java.util.Arrays.fill(image.data,y*w*s+960*s,(y+1)*w*s,0);
        return image;
    }
    public boolean exists(String key){return scale==1;}
    public void save(String key,Hd.Pixels image)throws IOException{
        if(scale==1||scale==0)throw new AssertionError("unexpected write");
        count++;
        sha.update(key.getBytes("US-ASCII"));
        int s=Math.abs(scale);
        byte[] row=new byte[image.w*4];
        for(int y=0;y<image.h;y++){
            for(int x=0;x<image.w;x++){
                int i=y*image.w+x,v=image.data[i];
                if(image.w==1024*s && (x<960*s||y<64*s) && v!=i*123457)throw new AssertionError("atlas changed");
                for(int b=0;b<4;b++)row[x*4+b]=(byte)(v>>>(8*b));
            }
            sha.update(row);
        }
    }
    public static void main(String[] args)throws Exception{
        if(Hd.valid(64,63,32,32)||Hd.valid(32,32,32,32)||Hd.valid(160,160,32,32))throw new AssertionError();
        for(int scale:new int[]{0,1,-2,2,3,4}){
            Probe test=new Probe(scale);
            Hd.run(new FileInputStream(args[0]),test);
            if(test.count!=(scale<0?65:scale<2?0:66))throw new AssertionError(scale);
            System.out.printf("%d %d %064x%n",scale,test.count,new java.math.BigInteger(1,test.sha.digest()));
        }
    }
}

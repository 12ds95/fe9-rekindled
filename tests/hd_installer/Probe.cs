using System;
using System.IO;
using System.Security.Cryptography;
using System.Text;
class Probe(int scale) : Hd.IFiles
{
    int count;
    readonly IncrementalHash sha=IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
    public bool Exists(string key)=>scale==1;
    public Hd.Pixels Load(string key,int w,int h)
    {
        if(scale==0)return null;
        int s=Math.Abs(scale);
        int[] data=new int[w*h*s*s];
        for(int i=0;i<data.Length;i++)data[i]=unchecked(i*123457);
        if(w==1024 && scale>0)
            for(int y=64*s;y<h*s;y++)Array.Clear(data,y*w*s+960*s,64*s);
        return new(w*s,h*s,data);
    }
    public void Save(string key,Hd.Pixels image)
    {
        if(scale==0||scale==1)throw new Exception("unexpected write");
        count++;
        sha.AppendData(Encoding.ASCII.GetBytes(key));
        int s=Math.Abs(scale);
        byte[] row=new byte[image.W*4];
        for(int y=0;y<image.H;y++){
            for(int x=0;x<image.W;x++){
                int i=y*image.W+x,v=image.Data[i];
                if(image.W==1024*s && (x<960*s||y<64*s) && v!=unchecked(i*123457))throw new Exception("atlas changed");
                System.Buffers.Binary.BinaryPrimitives.WriteInt32LittleEndian(row.AsSpan(x*4),v);
            }
            sha.AppendData(row);
        }
    }
    static void Main(string[] args)
    {
        if(Hd.Valid(64,63,32,32)||Hd.Valid(32,32,32,32)||Hd.Valid(160,160,32,32))throw new Exception();
        foreach(int n in new[]{0,1,-2,2,3,4}){
            var test=new Probe(n);
            Hd.Run(File.OpenRead(args[0]),test);
            if(test.count!=(n<0?65:n<2?0:66))throw new Exception();
            Console.WriteLine($"{n} {test.count} {Convert.ToHexStringLower(test.sha.GetHashAndReset())}");
            test.sha.Dispose();
        }
    }
}

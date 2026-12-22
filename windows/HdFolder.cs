using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;

internal sealed class HdFolder : Hd.IFiles
{
    readonly Dictionary<string,string> files=new(StringComparer.OrdinalIgnoreCase);
    readonly string staging;
    static string Key(string path)=>Path.GetFileNameWithoutExtension(path).ToLowerInvariant().Replace("_m_","_");
    void Index(string dir)
    {
        foreach(string path in Directory.EnumerateFileSystemEntries(dir)){
            var attr=File.GetAttributes(path);
            if((attr&FileAttributes.ReparsePoint)!=0)throw new IOException("发现链接，无法排除同名纹理。");
            if((attr&FileAttributes.Directory)!=0){Index(path);continue;}
            if(Path.GetExtension(path).ToLowerInvariant() is not (".png" or ".dds"))continue;
            string key=Key(path);
            if(!files.TryAdd(key,path))files[key]=null;
        }
    }
    HdFolder(string root,string temp){staging=temp;Index(root);}
    public bool Exists(string key)=>files.ContainsKey(key);
    static void Copy(Bitmap bmp,int[] pixels,bool writing)
    {
        var bits=bmp.LockBits(new Rectangle(0,0,bmp.Width,bmp.Height),
            writing?ImageLockMode.WriteOnly:ImageLockMode.ReadOnly,PixelFormat.Format32bppArgb);
        try{
            for(int y=0;y<bmp.Height;y++){
                IntPtr row=bits.Scan0+y*bits.Stride;
                if(writing)Marshal.Copy(pixels,y*bmp.Width,row,bmp.Width);
                else Marshal.Copy(row,pixels,y*bmp.Width,bmp.Width);
            }
        }finally{bmp.UnlockBits(bits);}
    }
    public Hd.Pixels Load(string key,int w,int h)
    {
        if(!files.TryGetValue(key,out string path)||path==null||!path.EndsWith(".png",StringComparison.OrdinalIgnoreCase))return null;
        using var file=File.OpenRead(path);
        Span<byte> header=stackalloc byte[24];
        if(file.Length<24||file.Length>64*1024*1024)return null;
        file.ReadExactly(header);
        if(!header[..8].SequenceEqual(new byte[]{137,80,78,71,13,10,26,10}) ||
           !Hd.Valid(System.Buffers.Binary.BinaryPrimitives.ReadInt32BigEndian(header[16..]),
                     System.Buffers.Binary.BinaryPrimitives.ReadInt32BigEndian(header[20..]),w,h))return null;
        file.Position=0;
        try{
            using var image=new Bitmap(file);
            if(!Hd.Valid(image.Width,image.Height,w,h))return null;
            int[] pixels=new int[image.Width*image.Height];
            Copy(image,pixels,false);
            return new(image.Width,image.Height,pixels);
        }catch(ArgumentException){return null;}
    }
    public void Save(string key,Hd.Pixels image)
    {
        using var bmp=new Bitmap(image.W,image.H,PixelFormat.Format32bppArgb);
        Copy(bmp,image.Data,true);
        string path=Path.Combine(staging,key+".png");
        using(var file=new FileStream(path,FileMode.CreateNew,FileAccess.Write))bmp.Save(file,ImageFormat.Png);
        using var check=new Bitmap(path);
        var copy=new int[image.Data.Length];
        if(check.Width!=image.W||check.Height!=image.H)throw new IOException("高清尺寸回读失败。");
        Copy(check,copy,false);
        if(!image.Data.AsSpan().SequenceEqual(copy))throw new IOException("纹理回读失败。");
    }
    public static string Generate(string user,Action requireClosed)
    {
        requireClosed();
        var settings=new Settings(user);
        if(!File.Exists(settings.Target)||Patch.Hash(settings.Target)!=Edition.Full.Hash)
            throw new IOException("请先安装本版完整改版。");
        string root=user;
        foreach(string part in new[]{"Load","Textures","GFEJ01"}){
            root=Path.Combine(root,part);
            if(!Directory.Exists(root)||new DirectoryInfo(root).LinkTarget!=null)
                throw new IOException("请先将高清包解压到 Load\\Textures\\GFEJ01。");
        }
        string dest=Path.Combine(root,Hd.DirectoryName);
        if(Directory.Exists(dest)||File.Exists(dest))throw new IOException("已有补充目录，未覆盖。重新生成前请先移出 "+dest);
        string temp=Path.Combine(user,".fe9-"+Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(temp);
        try{
            var index=new HdFolder(root,temp);
            using var recipe=Assembly.GetExecutingAssembly().GetManifestResourceStream("hd.gz");
            string message=Hd.Run(recipe,index);
            requireClosed();
            var current=new HdFolder(root,temp);
            foreach(var p in Directory.EnumerateFiles(temp))
                if(current.Exists(Key(p)))throw new IOException("生成期间纹理目录发生变化，请重试。");
            if(Directory.GetFiles(temp).Length!=0)Directory.Move(temp,dest);
            return message;
        }finally{if(Directory.Exists(temp))Directory.Delete(temp,true);}
    }
}

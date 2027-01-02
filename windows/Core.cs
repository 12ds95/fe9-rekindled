using System;
using System.Buffers.Binary;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

internal record Edition(string Title, string Resource, string Hash, int Length, int Writes, int Guards)
{
    public static readonly Edition Plus = new("原版增强", "plus.gz",
        "EB412F25C4DFC6CB0847DBC0746474D57F5FE7274DAA94E6F6FF85DECBDE7229",5755390,147538,1061);
    public static readonly Edition Full = new("完整改版", "full.gz",
        "4B1822FF62337DDD41821D5EBC969B646D24468806E07452B891CD892ED39C7F",15985375,410146,409);
    public static bool Known(string hash) => hash == Plus.Hash || hash == Full.Hash ||
        hash == "9B67EAC980A985236B39F4FF027740A839B758284F0135290D17A005E91411A3" || // dev189-cn1 FULL
        hash == "390E60A63C357D7A241FBAC9EFC43B4A94F1B0787BBC5EF1E9A10FC604E9D455" || // dev196 PLUS
        hash == "0E7B272B6AD62ACAF749B30F1CF5C2323C1593F87ACF07AEA89E7C87D50BF053" || // dev190 PLUS
        hash == "D2A2E0D792D2B3B1DA863BCE7D1136F9D0801325784F839014656A1789EC7A5B" || // dev196 FULL
        hash == "972794871F02B598AFE3A4D1914341C106D2BE27AEF03DDAFEC6D3A92978BA23" || // dev190 FULL
        hash == "77C972A7A2BE130AB6564DDCDC23150DEBFF4F51FCC8EC062F402875012B93CD" || // dev189-cn1 PLUS
        hash == "0168DF17627A5B1A05D7F52DF5852FB4FCB9A6993FA64C6BB29BFC942500FAB0" || // dev189 plus
        hash == "B1F1A7B57426696EC2B1FB36430DDA97F7D09BC2E7C14C6E1D1B3AF7FA2A989C" || // dev189 full
        hash == "6E8B947C389F52EC610EA1400A14EC5CDDC980DDFD3CD5939D233F61BF74BD9B" || // dev186 Full
        hash == "D4314A7308F29C3E45D39155E060D33AAFAE6CB453A40AA4D604D3AA3B528E53" || // dev184 Plus
        hash == "FDE0AEDF59FF0470D0FD3E7381EFE47A1DD2522A22F8ED5264C33EFAAE67ACF5" || // dev187 Full
        hash == "16CA365E8E336ECF152DE3EB0C602269434AD5ACBE8EC2BB8FDF1D6E7B1D63FB" || // dev187 Plus
        hash == "4C2BD52A19EFEBD5BBFA231E8E199F67A0270411D46930F80C4E3E447A786833" || // dev188 Full
        hash == "A030B6D406DB46A530D1835D3FC5E9A991480FDBA70CEFF5F98A5524E5B2B05B" || // dev188 Plus
        hash == "AAAD065370E79E7442C6BAE379365451D237EC3E7E9F1439805D91FA58A5879F" || // dev185 Full
        hash == "1D570F29E7B2896B85EFBEDA11FBB9308C4474332ACE9239AD01FB7931FE8281" || // dev184 Full
        hash == "4FFCCA4CC24526D998B848035EE4ED26DC4532AB3B9B7AC6F82AA081FE3B0CD0" || // dev183 Full
        hash == "0285FCCB43EC61DB6B84C30779A62D1DF3C4541AD2342A6864374C3CD3E03860" || // dev181 Vanilla+
        hash == "54C417F100250F86748EE67FF04B8E9330335CCA2E77FB511E3FA876414AAF3E" || // dev182 Full
        hash == "D4FDBFB0E4B74A554F5B0031AB79CC5B6A23018FD6AD5B3A08B1B6C4E92E29C8" || // dev181 Full
        hash == "95FD2CEB62C90FC11DCED951FBF2CCAA843A573365ED53D9DB4E1D2BEC1A6F10" || // dev180 Full
        hash == "221BC9B3868E3B1F508B0ED1CFE492A76A8A5CC444CC1EB2EB460570A9769308" || // dev180 Vanilla+
        hash == "55F83EB95D1983DD0A37ACA0DD6E639C1BBE74A15AEF958499A9D56056058B57" || // dev179 Full
        hash == "9F57F4AE5AA52A2C9665730ECBDD99715B6E6D9C539EACCBF6AF065461FE89C8" || // dev175 Vanilla+
        hash == "BDE3F37EE01B42F31FFAD1FDA378549D0869E17BE03D852317B01C709C7A5CCE" || // dev178 Full
        hash == "DE2721213AEA62FE545F6218F922A09CBC6127FF7E6D0AE038C5ED2402E5585A" || // dev177 Full
        hash == "8DD300B49FB5B0C949B9793E3985D2ADF70B87E7602AF4FB016FBCD283B986BF" || // dev176 Full
        hash == "158E60176F097C2BECA2FAFA42463629871A243E55535E4FEE7016295AF4C8A8"; // Published dev175 Full
}

internal static class Dolphin
{
    // Official builds also store the revision as a NUL-terminated Common::GetScmRevStr.
    const string Revision = @"([2-9]\d(?:0[1-9]|1[0-2]))([a-z]?)(?:-(\d+))?";
    public static bool NeedsConfirmation(string value)
    {
        var match = Regex.Match(value ?? "", "^" + Revision + "$");
        if (!match.Success) return true;
        int date = int.Parse(match.Groups[1].Value);
        return date < 2609 || (date == 2609 && match.Groups[2].Length == 0);
    }
    public static string VersionOf(string exe)
    {
        if (!File.Exists(exe) || !Path.GetFileName(exe).Equals("Dolphin.exe", StringComparison.OrdinalIgnoreCase))
            throw new IOException("请选择官方 Dolphin.exe。");
        var v = FileVersionInfo.GetVersionInfo(exe);
        foreach (string field in new[]{v.ProductVersion,v.FileVersion})
            if (field != null && Regex.IsMatch(field, "^" + Revision + "$")) return field;
        using var file = File.OpenRead(exe);
        var buf = new byte[65536 + 64];
        int keep = 0, n;
        while ((n = file.Read(buf, keep, 65536)) != 0)
        {
            string text = Encoding.Latin1.GetString(buf,0,n+keep);
            var match = Regex.Match(text, @"Dolphin " + Revision + @"\x00");
            if (match.Success) return match.Value[8..^1];
            keep = Math.Min(text.Length, 64);
            Buffer.BlockCopy(buf,text.Length-keep,buf,0,keep);
        }
        return null;
    }
    public static string UserDir(string folder, bool local, string custom, string docs, string roaming)
    {
        if (local || File.Exists(Path.Combine(folder,"portable.txt"))) return Path.Combine(folder,"User");
        if (!string.IsNullOrWhiteSpace(custom)) return custom;
        if (!string.IsNullOrEmpty(docs) && Directory.Exists(Path.Combine(docs,"Dolphin Emulator")))
            return Path.Combine(docs,"Dolphin Emulator");
        return string.IsNullOrEmpty(roaming) ? Path.Combine(folder,"User") : Path.Combine(roaming,"Dolphin Emulator");
    }
}

internal static class Patch
{
    const string GczHash = "CF0E8F2C9E09D2E8A7F927268BAA4975FE664BE76EFA59EF6E3DCDF11804C816";
    const string RawHash = "2E11F13D2739EAECAB0B2CF88802EE27831695F565EA8EF6C8BD03DE53AE052D";
    const long GczSize = 1328224504L, RawSize = 1459978240L;
    public static string Hash(string path)
    {
        using var f = File.OpenRead(path);
        return Convert.ToHexString(SHA256.HashData(f));
    }
    // The recipe uses logical disc offsets. GCM and ISO already store these bytes in order.
    public const string Warning = "镜像未通过汉化 V1.2 校验。继续安装可能导致改版失效、游戏异常甚至崩溃，出现问题需自行排查。建议先备份普通存档。";
    internal sealed class Consent
    {
        string pending,accepted;
        public bool Blocked => pending!=null;
        public void Select(string risk){pending=risk;accepted=null;}
        public void Accept(){accepted=pending;pending=null;}
        public bool Needs(string risk)=>risk!=null && risk!=accepted;
    }
    public static string Inspect(Stream game)
    {
        Span<byte> header=stackalloc byte[32];
        game.ReadExactly(header);
        bool gcz=BinaryPrimitives.ReadUInt32LittleEndian(header)==0xb10bc001;
        if(!gcz && BinaryPrimitives.ReadUInt32BigEndian(header[28..])!=0xc2339f3d)
            throw new IOException("无法识别游戏镜像，请选择 GCZ、GCM 或 ISO。");
        game.Position=0;
        string hash=Convert.ToHexString(SHA256.HashData(game));
        bool verified=gcz ? game.Length==GczSize && hash==GczHash : game.Length==RawSize && hash==RawHash;
        return verified?null:hash;
    }
    static Func<uint,uint> Reader(Stream game)
    {
        Span<byte> magic=stackalloc byte[4];
        game.Position=0;
        game.ReadExactly(magic);
        bool gcz=BinaryPrimitives.ReadUInt32LittleEndian(magic)==0xb10bc001;
        if(gcz)return new Gcz(game).Word;
        return offset => {
            Span<byte> word = stackalloc byte[4];
            game.Position = offset;
            game.ReadExactly(word);
            return BinaryPrimitives.ReadUInt32BigEndian(word);
        };
    }
    private sealed class Gcz
    {
        readonly Stream game;
        readonly ulong[] offsets;
        readonly int start;
        readonly byte[] buffer;
        int cached = -1;
        public Gcz(Stream file)
        {
            game = file;
            game.Position = 0;
            using var header = new BinaryReader(file, Encoding.UTF8, true);
            if (header.ReadUInt32()!=0xb10bc001) throw new IOException("GCZ 文件头错误。");
            file.Position = 8;
            ulong end = header.ReadUInt64();
            file.Position = 24;
            int size=header.ReadInt32(), count=header.ReadInt32();
            if (size<512 || size>1048576 || size%4!=0 || count<1 || count>3000000) throw new IOException("GCZ 分块异常。");
            buffer = new byte[size];
            start = 32+12*count;
            offsets = new ulong[count+1];
            for (int i=0;i<count;i++) offsets[i]=header.ReadUInt64();
            offsets[count]=end;
        }
        public uint Word(uint address)
        {
            int block=(int)(address/buffer.Length);
            if (block>=offsets.Length-1) throw new IOException("GCZ 数据不完整。");
            if (block!=cached)
            {
                ulong pos=offsets[block] & long.MaxValue;
                ulong end=offsets[block+1] & long.MaxValue;
                if (end<=pos || end-pos>(ulong)buffer.Length || end>(ulong)(game.Length-start))
                    throw new IOException("GCZ 偏移异常。");
                int n=(int)(end-pos);
                game.Position=start+(long)pos;
                if (offsets[block] > long.MaxValue){
                    if(n!=buffer.Length)throw new IOException("GCZ 数据块不完整。");
                    game.ReadExactly(buffer);
                }
                else
                {
                    using var z=new ZLibStream(game,CompressionMode.Decompress,true);
                    z.ReadExactly(buffer);
                }
                cached=block;
            }
            return BinaryPrimitives.ReadUInt32BigEndian(buffer.AsSpan((int)(address%buffer.Length)));
        }
    }
    public static string Build(string rom, Edition edition, string output, Func<string,bool> approveImage)
    {
        using var game = File.OpenRead(rom);
        string risk=Inspect(game);
        if(risk!=null && !approveImage(risk))throw new OperationCanceledException();
        var discWord=Reader(game);
        // Always authenticate the recipe, including when the image supplies different guard words.
        string expected = edition==Edition.Plus
            ? "0BD3F557A0D6E89279BBD6AD48B57ABC557262FD88458F973A7F42ACDBCAED9D"
            : "491A4FB0BE15AD721A8D1800528E5A455FE4AEDC47B0ABE0BE99D92EF2E4C85D";
        using var ops=SHA256.Create();
        using var config=SHA256.Create();
        using var asset = typeof(Patch).Assembly.GetManifestResourceStream(edition.Resource)
            ?? throw new IOException("安装包缺少补丁。");
        using var recipe = new BinaryReader(new BufferedStream(new CryptoStream(new GZipStream(asset,CompressionMode.Decompress),ops,CryptoStreamMode.Read),65536));
        uint ReadWord() => BinaryPrimitives.ReverseEndianness(recipe.ReadUInt32());
        if (ReadWord()!=0x46453941) throw new IOException("补丁格式不符。");
        int writes=0,guards=0;
        uint addr=0;
        using (var file = new FileStream(output, FileMode.CreateNew, FileAccess.Write, FileShare.None,65536))
        using (var result = new BufferedStream(new CryptoStream(file, config, CryptoStreamMode.Write),65536))
        {
            for (int op; (op=recipe.ReadByte())!=255;)
            {
                if (op==0)
                {
                    int length=BinaryPrimitives.ReverseEndianness(recipe.ReadUInt16());
                    result.Write(recipe.ReadBytes(length));
                    continue;
                }
                if (op>3) throw new IOException("补丁格式错误。");
                addr=unchecked(addr+ReadWord());
                string line=$"0x{addr:X8}:dword:0x{ReadWord():X8}";
                if (op!=1)
                {
                    uint value=ReadWord();
                    if(op==3){value=discWord(value);guards++;}
                    line+=$":0x{value:X8}";
                }
                result.Write(Encoding.ASCII.GetBytes(line+"\n"));
                writes++;
            }
            result.Flush();
            file.Flush(true);
        }
        string hash=Convert.ToHexString(config.Hash);
        if (writes!=edition.Writes || guards!=edition.Guards || recipe.BaseStream.ReadByte()!=-1 ||
            Convert.ToHexString(ops.Hash)!=expected || (risk==null && hash!=edition.Hash) ||
            new FileInfo(output).Length!=edition.Length || Hash(output)!=hash)
            throw new IOException("补丁校验失败，未安装。");
        return hash;
    }
}

// A sidecar records both sides of a pending atomic replacement, including first install
// and restore. A changed file or damaged backup is never treated as managed.
internal sealed class Settings
{
    public readonly string Target;
    readonly string backup,journal;
    record State(string Original,string From,string To,string CustomFrom=null,string CustomTo=null);
    public Settings(string user)
    {
        string dir=Path.Combine(user,"GameSettings");
        if(!Path.IsPathFullyQualified(user) || !Directory.Exists(dir) ||
           !Directory.Exists(Path.Combine(user,"Config")))
            throw new IOException("未识别 Dolphin 用户目录，请先运行一次 Dolphin，或选择包含 Config 和 GameSettings 的目录。");
        Target=Path.Combine(dir,"GFEJ01.ini");
        backup=Target+".fe9.bak";
        journal=Target+".fe9.json";
    }
    static string Digest(string path)
    {
        if (Directory.Exists(path) || new FileInfo(path).LinkTarget!=null)
            throw new IOException("配置位置有目录或链接，请手动检查。");
        return File.Exists(path)?Patch.Hash(path):null;
    }
    void Save(State state)
    {
        string temp=journal+"."+Guid.NewGuid()+".tmp";
        try
        {
            using(var file=new FileStream(temp,FileMode.CreateNew,FileAccess.Write)){
                JsonSerializer.Serialize(file,state);file.Flush(true);
            }
            File.Move(temp,journal,true);
        }
        finally{File.Delete(temp);}
    }
    State Read(string actual)
    {
        string saved=Digest(backup);
        if(Digest(journal)==null){
            if(saved!=null)throw new IOException("已有未关联的备份，请先检查。");
            return null;
        }
        var s=JsonSerializer.Deserialize<State>(File.ReadAllBytes(journal));
        string custom=s==null?null:actual==s.From?s.CustomFrom:s.CustomTo;
        if(custom!=null && custom!=Edition.Full.Resource && custom!=Edition.Plus.Resource)
            throw new IOException("安装记录异常。");
        if(s==null || (actual!=s.From && actual!=s.To) ||
           (actual!=s.Original && custom==null && !Edition.Known(actual)) ||
           (saved!=s.Original && !(actual==s.Original && saved==null)))
            throw new IOException("配置或备份已被更改，停止操作，保留现有文件。");
        if(actual==s.Original){
            if(saved!=null)File.Delete(backup);
            File.Delete(journal);
            return null;
        }
        if(s.From!=actual || s.To!=actual)Save(new(s.Original,actual,actual,custom,custom));
        return new(s.Original,actual,actual,custom,custom);
    }
    public bool Matches(Edition edition)
    {
        string hash=Digest(Target);
        return hash==edition.Hash || (hash!=null && Read(hash)?.CustomFrom==edition.Resource);
    }
    public void Apply(string rom, Edition edition, Func<string,bool> approve, Action beforeWrite, Func<string,bool> approveImage)
    {
        bool restore=edition==null;
        string temp=Target+"."+Guid.NewGuid()+".tmp";
        try
        {
            string generated=restore?null:Patch.Build(rom,edition,temp,approveImage);
            beforeWrite();
            var actual=Digest(Target);
            var state=Read(actual);
            if(restore && state==null)throw new IOException("没有本助手管理的配置。");
            if(!restore && actual==generated){
                if(state==null)throw new IOException("已有相同配置，未接管。请使用原安装方式管理。");
                return;
            }
            string original=state==null?actual:state.Original;
            string next=restore?original:generated;
            if(state==null && actual!=null && !approve(backup))throw new OperationCanceledException();
            beforeWrite();
            if(Digest(Target)!=actual)throw new IOException("配置已变化，请重试。");
            if(state!=null && Digest(backup)!=original)throw new IOException("备份已变化。");
            if(restore && original!=null)File.Copy(backup,temp);
            if(next!=null && Digest(temp)!=next)throw new IOException("临时文件校验失败。");
            Save(new(original,actual,next,state?.CustomFrom,!restore && next!=edition.Hash?edition.Resource:null));
            try
            {
                if(state==null && actual!=null){
                    File.Copy(Target,backup);
                    if(Digest(backup)!=actual)throw new IOException("备份校验失败。");
                }
                if(Digest(Target)!=actual)throw new IOException("配置已变化。");
                if(next==null)File.Delete(Target);
                else if(actual==null)File.Move(temp,Target);
                else File.Replace(temp,Target,null);
                if(Digest(Target)!=next)throw new IOException("配置回读失败，请检查备份。");
            }
            finally{Read(Digest(Target));}
        }
        finally{File.Delete(temp);}
    }
}

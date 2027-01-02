using System;
using System.IO;
using static System.IO.Path;

class Check
{
    static void Assert(bool ok,string label)
    {
        if(!ok)throw new Exception(label);
        Console.WriteLine("ok "+label);
    }
    static void Denied(Action act,string label)
    {
        try{act();}catch(Exception e)when(e is IOException || e is OperationCanceledException){
            Console.WriteLine("blocked "+label);return;
        }
        throw new Exception(label);
    }
    static void Main(string[] args)
    {
        Assert(Edition.Known("D2A2E0D792D2B3B1DA863BCE7D1136F9D0801325784F839014656A1789EC7A5B"),"dev196 FULL recognized");
        Assert(Edition.Known("972794871F02B598AFE3A4D1914341C106D2BE27AEF03DDAFEC6D3A92978BA23"),"dev190 FULL recognized");
        Assert(Edition.Known("390E60A63C357D7A241FBAC9EFC43B4A94F1B0787BBC5EF1E9A10FC604E9D455"),"dev196 PLUS recognized");
        Assert(Edition.Known("0E7B272B6AD62ACAF749B30F1CF5C2323C1593F87ACF07AEA89E7C87D50BF053"),"dev190 PLUS recognized");
        Assert(Edition.Known("158E60176F097C2BECA2FAFA42463629871A243E55535E4FEE7016295AF4C8A8"),"dev175 Full recognized");
        Assert(Edition.Known("DE2721213AEA62FE545F6218F922A09CBC6127FF7E6D0AE038C5ED2402E5585A"),"dev177 Full recognized");
        Assert(Edition.Known("BDE3F37EE01B42F31FFAD1FDA378549D0869E17BE03D852317B01C709C7A5CCE"),"dev178 Full recognized");
        Assert(Edition.Known("55F83EB95D1983DD0A37ACA0DD6E639C1BBE74A15AEF958499A9D56056058B57"),"dev179 Full recognized");
        Assert(Edition.Known("9F57F4AE5AA52A2C9665730ECBDD99715B6E6D9C539EACCBF6AF065461FE89C8"),"dev175 Plus recognized");
        Assert(Edition.Known("95FD2CEB62C90FC11DCED951FBF2CCAA843A573365ED53D9DB4E1D2BEC1A6F10"),"dev180 Full recognized");
        Assert(Edition.Known("221BC9B3868E3B1F508B0ED1CFE492A76A8A5CC444CC1EB2EB460570A9769308"),"dev180 Plus recognized");
        Assert(Edition.Known("D4FDBFB0E4B74A554F5B0031AB79CC5B6A23018FD6AD5B3A08B1B6C4E92E29C8"),"dev181 Full recognized");
        Assert(Edition.Known("54C417F100250F86748EE67FF04B8E9330335CCA2E77FB511E3FA876414AAF3E"),"dev182 Full recognized");
        Assert(Edition.Known("4FFCCA4CC24526D998B848035EE4ED26DC4532AB3B9B7AC6F82AA081FE3B0CD0"),"dev183 Full recognized");
        Assert(Edition.Known("0285FCCB43EC61DB6B84C30779A62D1DF3C4541AD2342A6864374C3CD3E03860"),"dev181 Plus recognized");
        Assert(Edition.Known("6E8B947C389F52EC610EA1400A14EC5CDDC980DDFD3CD5939D233F61BF74BD9B"),"dev186 Full recognized");
        Assert(Edition.Known("D4314A7308F29C3E45D39155E060D33AAFAE6CB453A40AA4D604D3AA3B528E53"),"dev184 Plus recognized");
        Assert(Edition.Known("FDE0AEDF59FF0470D0FD3E7381EFE47A1DD2522A22F8ED5264C33EFAAE67ACF5"),"dev187 Full recognized");
        Assert(Edition.Known("16CA365E8E336ECF152DE3EB0C602269434AD5ACBE8EC2BB8FDF1D6E7B1D63FB"),"dev187 Plus recognized");
        Assert(Edition.Known("B1F1A7B57426696EC2B1FB36430DDA97F7D09BC2E7C14C6E1D1B3AF7FA2A989C"),"dev189 full recognized");
        Assert(Edition.Known("9B67EAC980A985236B39F4FF027740A839B758284F0135290D17A005E91411A3"),"dev189-cn1 FULL recognized");
        Assert(Edition.Known("77C972A7A2BE130AB6564DDCDC23150DEBFF4F51FCC8EC062F402875012B93CD"),"dev189-cn1 PLUS recognized");
        Assert(Edition.Known("0168DF17627A5B1A05D7F52DF5852FB4FCB9A6993FA64C6BB29BFC942500FAB0"),"dev189 plus recognized");
        Assert(Edition.Known("4C2BD52A19EFEBD5BBFA231E8E199F67A0270411D46930F80C4E3E447A786833"),"dev188 Full recognized");
        Assert(Edition.Known("A030B6D406DB46A530D1835D3FC5E9A991480FDBA70CEFF5F98A5524E5B2B05B"),"dev188 Plus recognized");
        Assert(Edition.Known("AAAD065370E79E7442C6BAE379365451D237EC3E7E9F1439805D91FA58A5879F"),"dev185 Full recognized");
        Assert(Edition.Known("1D570F29E7B2896B85EFBEDA11FBB9308C4474332ACE9239AD01FB7931FE8281"),"dev184 Full recognized");
        foreach(string v in new[]{null,"5.0","2606","2609","2609-3","unknown","2613"})
            Assert(Dolphin.NeedsConfirmation(v),"prompt "+v);
        foreach(string v in new[]{"2609a","2609b","2609a-4","2612","2703"})
            Assert(!Dolphin.NeedsConfirmation(v),"allow "+v);
        var dir=Directory.CreateTempSubdirectory("苍炎 测试 ").FullName;
        try{
            string rom=args[0], global=Combine(dir,"Config","Dolphin.ini"), exe=Combine(dir,"Dolphin.exe");
            Directory.CreateDirectory(GetDirectoryName(global));
            Directory.CreateDirectory(Combine(dir,"GameSettings"));
            File.WriteAllText(global,"CPUThread = False");
            Denied(()=>new Settings(Combine(dir,"Config")),"wrong root");
            File.WriteAllText(exe,new string(' ',65533)+"Dolphin 2609b\0");
            Assert(Dolphin.VersionOf(exe)=="2609b","revision across buffer");
            string pick(bool local=false,string custom=null)=>Dolphin.UserDir(dir,local,custom,dir,Combine(dir,"roaming"));
            Assert(pick()==Combine(dir,"roaming","Dolphin Emulator"),"roaming");
            Directory.CreateDirectory(Combine(dir,"Dolphin Emulator"));
            Assert(pick()==Combine(dir,"Dolphin Emulator"),"documents");
            Assert(pick(false,dir)==dir && pick(true,dir)==Combine(dir,"User"),"registry");
            File.WriteAllText(Combine(dir,"portable.txt"),"");
            Assert(pick(false,dir)==Combine(dir,"User"),"portable");
            var s=new Settings(dir);
            string ini=s.Target;
            bool warn=args.Length==4 && args[3]=="--warn";
            var consent=new Patch.Consent();
            consent.Select("first");
            Assert(consent.Blocked && consent.Needs("first"),"unconfirmed selection");
            consent.Accept();
            Assert(!consent.Blocked && !consent.Needs("first") && consent.Needs("changed"),"risk scope");
            consent.Select("first");
            Assert(consent.Blocked,"reselection resets consent");
            consent.Select(null);
            Assert(!consent.Blocked,"verified selection");
            int prompts=0;
            void apply(Edition ed)=>s.Apply(rom,ed,_=>true,()=>{},_=>{prompts++;return true;});
            Denied(()=>s.Apply(exe,Edition.Full,_=>true,()=>{},_=>true),"invalid image");
            if(warn){
                File.WriteAllText(ini,"untouched");
                int warnings=0;
                for(int attempt=1;attempt<=2;attempt++){
                    try{
                        s.Apply(rom,Edition.Plus,_=>true,()=>{},risk=>{
                            if(!consent.Blocked)consent.Select(risk);
                            warnings++;
                            return !consent.Needs(risk);
                        });
                        throw new Exception("accepted declined image");
                    }catch(OperationCanceledException){}
                    Assert(warnings==attempt && consent.Blocked && File.ReadAllText(ini)=="untouched" &&
                        Directory.GetFiles(GetDirectoryName(ini)).Length==1,"cancel stays locked and unchanged");
                }
                consent.Accept();
                Assert(!consent.Blocked,"explicit acceptance unlocks");
                File.Delete(ini);
            }
            apply(Edition.Plus);
            Assert(File.ReadAllBytes(ini).AsSpan().SequenceEqual(File.ReadAllBytes(args[1])),"plus byte comparison");
            apply(Edition.Full);
            Assert(File.ReadAllBytes(ini).AsSpan().SequenceEqual(File.ReadAllBytes(args[2])),"full byte comparison");
            Assert(prompts==(warn?2:0),"image prompt count");
            s=new Settings(dir);
            Assert(s.Matches(Edition.Full) && !s.Matches(Edition.Plus),"installed profile after restart");
            apply(null);
            Assert(Directory.GetFiles(GetDirectoryName(ini)).Length==0,"clean restore");
            if(args.Length==4)return;
            File.WriteAllText(ini,"custom");
            Denied(()=>s.Apply(rom,Edition.Full,_=>false,()=>{},_=>false),"custom cancel");
            Assert(File.ReadAllText(ini)=="custom","cancel unchanged");
            apply(Edition.Full);
            apply(Edition.Plus);
            File.WriteAllText(ini+".fe9.bak","external");
            Denied(()=>apply(null),"modified backup");
            File.WriteAllText(ini+".fe9.bak","custom");
            File.WriteAllText(ini,"external");
            Denied(()=>apply(null),"modified target");
            File.Copy(args[1],ini,true);
            apply(null);
            Assert(File.ReadAllText(ini)=="custom" && Directory.GetFiles(GetDirectoryName(ini)).Length==1,"custom restore");
            Assert(File.ReadAllText(global)=="CPUThread = False","global preserved");
        }finally{Directory.Delete(dir,true);}
    }
}

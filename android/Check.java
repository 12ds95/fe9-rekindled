package org.fe9rekindled.installer;
import java.io.*;
class Check {
    public static void main(String[] args) throws Exception {
        Patch.Consent consent=new Patch.Consent();
        consent.select("first");
        if(!consent.blocked() || !consent.needs("first"))throw new AssertionError("unconfirmed selection");
        consent.accept();
        if(consent.blocked() || consent.needs("first") || !consent.needs("changed"))throw new AssertionError("risk scope");
        consent.select("first");
        if(!consent.blocked())throw new AssertionError("reselection must reset consent");
        consent.select(null);
        if(consent.blocked())throw new AssertionError("verified image");
        if(!Patch.needsConfirmation(0) || !Patch.needsConfirmation(43133) ||
           Patch.needsConfirmation(43134) || Patch.needsConfirmation(43135))
            throw new AssertionError("version policy");
        if (Patch.Edition.stored("FULL")!=Patch.Edition.LEGACY_FULL)
            throw new AssertionError("old Full preference");
        if (Patch.Edition.stored("FULL_176")!=Patch.Edition.OLD_176) throw new AssertionError("dev176 Full preference");
        if (Patch.Edition.stored("FULL_177")!=Patch.Edition.OLD_177) throw new AssertionError("dev177 Full preference");
        if (Patch.Edition.stored("FULL_178")!=Patch.Edition.OLD_178) throw new AssertionError("dev178 Full preference");
        if (Patch.Edition.stored("FULL_179")!=Patch.Edition.OLD_179) throw new AssertionError("dev179 Full preference");
        if (Patch.Edition.stored("PLUS")!=Patch.Edition.OLD_PLUS_175) throw new AssertionError("dev175 Plus preference");
        if (Patch.Edition.stored("FULL_180")!=Patch.Edition.OLD_180) throw new AssertionError("dev180 Full preference");
        if (Patch.Edition.stored("PLUS_180")!=Patch.Edition.OLD_PLUS_180) throw new AssertionError("dev180 Plus preference");
        if (Patch.Edition.stored("FULL_181")!=Patch.Edition.OLD_181) throw new AssertionError("dev181 Full preference");
        if (Patch.Edition.stored("FULL_182")!=Patch.Edition.OLD_182) throw new AssertionError("dev182 Full preference");
        if (Patch.Edition.stored("FULL_183")!=Patch.Edition.OLD_183) throw new AssertionError("dev183 Full preference");
        if (Patch.Edition.stored("PLUS_181")!=Patch.Edition.OLD_PLUS_181) throw new AssertionError("dev181 Plus preference");
        if (Patch.Edition.stored("FULL_186")!=Patch.Edition.OLD_186) throw new AssertionError("dev186 Full preference");
        if (Patch.Edition.stored("PLUS_184")!=Patch.Edition.OLD_PLUS_184) throw new AssertionError("dev184 Plus preference");
        if (Patch.Edition.stored("FULL_187")!=Patch.Edition.OLD_187) throw new AssertionError("dev187 Full preference");
        if (Patch.Edition.stored("PLUS_187")!=Patch.Edition.OLD_PLUS_187) throw new AssertionError("dev187 Plus preference");
        if (Patch.Edition.stored("FULL_189_CN1")!=Patch.Edition.OLD_189_CN1) throw new AssertionError("dev189-cn1 FULL");
        if (Patch.Edition.stored("PLUS_189_CN1")!=Patch.Edition.OLD_PLUS_189_CN1) throw new AssertionError("dev189-cn1 PLUS");
        if (Patch.Edition.stored("FULL_189")!=Patch.Edition.OLD_189) throw new AssertionError("dev189 full preference");
        if (Patch.Edition.stored("FULL_188")!=Patch.Edition.OLD_188) throw new AssertionError("dev188 Full preference");
        if (Patch.Edition.stored("PLUS_189")!=Patch.Edition.OLD_PLUS_189) throw new AssertionError("dev189 plus preference");
        if (Patch.Edition.stored("PLUS_188")!=Patch.Edition.OLD_PLUS_188) throw new AssertionError("dev188 Plus preference");
        if (Patch.Edition.stored("FULL_185")!=Patch.Edition.OLD_185) throw new AssertionError("dev185 Full preference");
        if (Patch.Edition.stored("FULL_184")!=Patch.Edition.OLD_184) throw new AssertionError("dev184 Full preference");
        if (Patch.Edition.stored("FULL_190")!=Patch.Edition.OLD_190 || Patch.Edition.stored("FULL_196")!=Patch.Edition.OLD_196 || Patch.Edition.stored("FULL_197")!=Patch.Edition.FULL) throw new AssertionError("FULL upgrade");
        if (Patch.Edition.stored("PLUS_190")!=Patch.Edition.OLD_PLUS_190 || Patch.Edition.stored("PLUS_196")!=Patch.Edition.OLD_PLUS_196 || Patch.Edition.stored("PLUS_197")!=Patch.Edition.PLUS) throw new AssertionError("PLUS upgrade");
        for (Patch.Edition e:Patch.Edition.values())
            if (Patch.Edition.stored(e.key())!=e) throw new AssertionError(e);
        try(FileInputStream game=new FileInputStream(args[0]);InputStream ops=new FileInputStream(args[1])){
            Patch.Image image=Patch.inspect(game);
            boolean warn=args.length==5 && args[4].equals("--warn");
            if((image.risk!=null)!=warn)throw new AssertionError("image classification");
            File output=new File(args[2]);
            consent.select(image.risk);
            int[] prompts={0};
            if(warn){
                for(int attempt=1;attempt<=2;attempt++){
                    try{
                        image.authorize(()->{prompts[0]++;return !consent.needs(image.risk);});
                        throw new AssertionError("accepted declined image");
                    }catch(IOException denied){
                        if(!denied.getMessage().startsWith("已取消"))throw denied;
                    }
                    if(prompts[0]!=attempt || !consent.blocked())throw new AssertionError("cancel unlocked action");
                }
            }
            String hash=Patch.generate(image,ops,output,Patch.Edition.valueOf(args[3]),()->{
                prompts[0]++;consent.accept();return !consent.needs(image.risk);
            });
            if(consent.blocked() || prompts[0]!=(warn?3:0))throw new AssertionError("image prompt count");
            System.out.println("configuration "+hash);
        }
    }
}

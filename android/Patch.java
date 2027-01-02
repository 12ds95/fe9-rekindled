package org.fe9rekindled.installer;

import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.security.*;
import java.util.zip.*;

final class Patch {
    static final String GCZ_HASH="cf0e8f2c9e09d2e8a7f927268baa4975fe664be76efa59ef6e3dcdf11804c816";
    enum Edition {
        PLUS("原版增强","plus.gz","eb412f25c4dfc6cb0847dbc0746474d57f5fe7274daa94e6f6ff85decbde7229",5755390,147538,1061),
        FULL("完整改版","full.gz","4b1822ff62337ddd41821d5ebc969b646d24468806e07452b891cd892ed39c7f",15985375,410146,409),
        OLD_196("完整改版 dev196",null,"d2a2e0d792d2b3b1da863bce7d1136f9d0801325784f839014656a1789ec7a5b",15985375,410146,409),
        OLD_PLUS_196("原版增强 dev196",null,"390e60a63c357d7a241fbac9efc43b4a94f1b0787bbc5ef1e9a10fc604e9d455",5755390,147538,1061),
        OLD_190("完整改版 dev190",null,"972794871f02b598afe3a4d1914341c106d2be27aef03ddafec6d3a92978ba23",15964237,409604,409),
        OLD_PLUS_190("原版增强 dev190",null,"0e7b272b6ad62acaf749b30f1cf5c2323c1593f87acf07aea89e7c87d50bf053",5737762,147086,1061),
        OLD_189_CN1("完整改版 dev189-cn1",null,"9b67eac980a985236b39f4ff027740a839b758284f0135290d17a005e91411a3",15960259,409502,409),
        OLD_PLUS_189_CN1("原版增强 dev189-cn1",null,"77c972a7a2be130ab6564ddcdc23150debff4f51fcc8ec062f402875012b93cd",5734330,146998,1061),
        OLD_186("完整改版 dev186",null,"6e8b947c389f52ec610ea1400a14ec5cddc980ddfd3cd5939d233f61bf74bd9b",11565923,296829,350),
        OLD_PLUS_184("原版增强 dev184",null,"d4314a7308f29c3e45d39155e060d33aafae6cb453a40aa4d604d3aa3b528e53",1352584,34648,1002),
        OLD_187("完整改版 dev187",null,"fde0aedf59ff0470d0fd3e7381efe47a1dd2522a22f8ed5264c33efaae67acf5",11647472,298920,350),
        OLD_PLUS_187("原版增强 dev187",null,"16ca365e8e336ecf152de3eb0c602269434ad5acbe8ec2bb8fdf1d6e7b1d63fb",1433665,36727,1002),
        OLD_189("完整改版 dev189",null,"b1f1a7b57426696ec2b1fb36430dda97f7d09bc2e7c14c6e1d1b3af7fa2a989c",11659679,299233,350),
        OLD_PLUS_189("原版增强 dev189",null,"0168df17627a5b1a05d7f52df5852fb4fcb9a6993fa64c6bb29bfc942500fab0",1433977,36735,1002),
        OLD_PLUS_188("原版增强 dev188",null,"a030b6d406db46a530d1835d3fc5e9a991480fdba70ceff5f98a5524e5b2b05b",1433977,36735,1002),
        OLD_188("完整改版 dev188",null,"4c2bd52a19efebd5bbfa231e8e199f67a0270411d46930f80c4e3e447a786833",11659289,299223,350),
        OLD_185("完整改版 dev185",null,"aaad065370e79e7442c6bae379365451d237ec3e7e9f1439805d91fa58a5879f",11559605,296667,350),
        OLD_184("完整改版 dev184",null,"1d570f29e7b2896b85efbeda11fbb9308c4474332ace9239ad01fb7931fe8281",11558786,296646,350),
        OLD_183("完整改版 dev183",null,"4ffcca4cc24526d998b848035ee4ed26dc4532ab3b9b7ac6f82aa081fe3b0cd0",11558474,296638,350),
        OLD_PLUS_181("原版增强 dev181",null,"0285fccb43ec61db6b84c30779a62d1df3c4541ad2342a6864374c3cd3e03860",1352272,34640,1002),
        OLD_181("完整改版 dev181",null,"d4fdbfb0e4b74a554f5b0031ab79cc5b6a23018fd6ad5b3a08b1b6c4e92e29c8",11536826,296089,347),
        OLD_182("完整改版 dev182",null,"54c417f100250f86748ee67ff04b8e9330335cca2e77fb511e3fa876414aaf3e",11537606,296109,347),
        OLD_PLUS_180("原版增强 dev180",null,"221bc9b3868e3b1f508b0ed1cfe492a76a8a5cc444cc1eb2eb460570a9769308",1349166,34562,1001),
        OLD_180("完整改版 dev180",null,"95fd2ceb62c90fc11dced951fbf2ccaa843a573365ed53d9db4e1d2bec1a6f10",11533303,296001,346),
        OLD_PLUS_175("原版增强 dev175",null,"9f57f4ae5aa52a2c9665730ecbdd99715b6e6d9c539eaccbf6af065461fe89c8",1317199,33747,976),
        OLD_179("完整改版 dev179",null,"55f83eb95d1983dd0a37aca0dd6e639c1bbe74a15aef958499a9d56056058b57",11508757,295373,346),
        OLD_178("完整改版 dev178",null,"bde3f37ee01b42f31ffad1fda378549d0869e17be03d852317b01c709c7a5cce",11499943,295147,424),
        OLD_177("完整改版 dev177",null,"de2721213aea62fe545f6218f922a09cbc6127ff7e6d0ae038c5ed2402e5585a",11497291,295079,390),
        OLD_176("完整改版 dev176",null,"8dd300b49fb5b0c949b9793e3985d2adf70b87e7602af4fb016fbcd283b986bf",11493708,294989,345),
        LEGACY_FULL("完整改版 dev175",null,"158e60176f097c2beca2fafa42463629871a243e55535e4fee7016295af4c8a8",11491727,294941,321);
        // Read the old preferences and any interrupted install using their original hashes.
        String key(){ return this==FULL ? "FULL_197" : this==PLUS ? "PLUS_197" : name(); }
        static Edition stored(String key){
            if ("FULL".equals(key)) return LEGACY_FULL;
            if ("FULL_176".equals(key)) return OLD_176;
            if ("FULL_177".equals(key)) return OLD_177;
            if ("FULL_178".equals(key)) return OLD_178;
            if ("FULL_179".equals(key)) return OLD_179;
            if ("PLUS".equals(key)) return OLD_PLUS_175;
            if ("FULL_180".equals(key)) return OLD_180;
            if ("PLUS_180".equals(key)) return OLD_PLUS_180;
            if ("FULL_181".equals(key)) return OLD_181;
            if ("FULL_182".equals(key)) return OLD_182;
            if ("FULL_183".equals(key)) return OLD_183;
            if ("FULL_185".equals(key)) return OLD_185;
            if ("FULL_184".equals(key)) return OLD_184;
            if ("FULL_186".equals(key)) return OLD_186;
            if ("FULL_187".equals(key)) return OLD_187;
            if ("FULL_189".equals(key)) return OLD_189;
            if ("FULL_188".equals(key)) return OLD_188;
            if ("FULL_189_CN1".equals(key)) return OLD_189_CN1;
            if ("FULL_190".equals(key)) return OLD_190;
            if ("FULL_196".equals(key)) return OLD_196;
            if ("FULL_197".equals(key)) return FULL;
            if ("PLUS_181".equals(key)) return OLD_PLUS_181;
            if ("PLUS_184".equals(key)) return OLD_PLUS_184;
            if ("PLUS_187".equals(key)) return OLD_PLUS_187;
            if ("PLUS_189".equals(key)) return OLD_PLUS_189;
            if ("PLUS_188".equals(key)) return OLD_PLUS_188;
            if ("PLUS_189_CN1".equals(key)) return OLD_PLUS_189_CN1;
            if ("PLUS_190".equals(key)) return OLD_PLUS_190;
            if ("PLUS_196".equals(key)) return OLD_PLUS_196;
            if ("PLUS_197".equals(key)) return PLUS;
            return valueOf(key);
        }
        final String title,asset,hash;
        final int size,count,guards;
        Edition(String title,String asset,String hash,int size,int count,int guards){
            this.title=title;this.asset=asset;this.hash=hash;
            this.size=size;this.count=count;this.guards=guards;
        }
    }
    static final long BASE=43134;
    static boolean needsConfirmation(long code){return code<BASE;}
    static final long GCZ_SIZE=1328224504L, RAW_SIZE=1459978240L;
    static final String RAW_HASH="2e11f13d2739eaecab0b2cf88802ee27831695f565ea8ef6c8bd03de53ae052d";
    static void check(boolean ok,String msg) throws IOException { if(!ok) throw new IOException(msg); }
    static String hex(byte[] bytes){
        StringBuilder sb=new StringBuilder();
        for(byte b:bytes) sb.append(Integer.toHexString((b & 255)+256).substring(1));
        return sb.toString();
    }
    static String digest(InputStream in,long len) throws IOException, NoSuchAlgorithmException {
        MessageDigest sha=MessageDigest.getInstance("SHA-256");
        byte[] buf=new byte[262144];
        int got;
        while((got=in.read(buf))!=-1){
            len-=got;
            if(len<0) return "";
            sha.update(buf,0,got);
        }
        return len==0 ? hex(sha.digest()) : "";
    }
    // Recipe offsets refer to the uncompressed disc, even when the source is GCZ.
    interface Disc { int word(int offset) throws IOException; }

    static final String WARNING="镜像未通过汉化 V1.2 校验。继续安装可能导致改版失效、游戏异常甚至崩溃，出现问题需自行排查。建议先备份普通存档。";
    // Consent belongs to this selection and activity only. Never persist acceptance.
    static final class Consent {
        String pending, accepted;
        void select(String risk){pending=risk;accepted=null;}
        void accept(){accepted=pending;pending=null;}
        boolean blocked(){return pending!=null;}
        boolean needs(String risk){return risk!=null && !risk.equals(accepted);}
    }
    static final class Image {
        final String risk;
        final Disc disc;
        Image(String risk,Disc disc){this.risk=risk;this.disc=disc;}
        Disc authorize(Confirmation ask)throws Exception{
            if(risk!=null && !ask.confirm()) throw new IOException("已取消，未更改配置。");
            return disc;
        }
    }
    interface Confirmation { boolean confirm() throws Exception; }
    static Image inspect(FileInputStream in) throws IOException, NoSuchAlgorithmException {
        FileChannel ch=in.getChannel();
        long size=ch.size();
        ByteBuffer header=read(ch,0,32);
        boolean gcz=header.getInt(0)==0x01c00bb1;
        check(gcz || header.getInt(28)==0xc2339f3d,"无法识别游戏镜像，请选择 GCZ、GCM 或 ISO。");
        ch.position(0);
        String hash=digest(in,size);
        check(!hash.isEmpty(),"无法完整读取镜像。");
        boolean verified=gcz ? size==GCZ_SIZE && GCZ_HASH.equals(hash)
                             : size==RAW_SIZE && RAW_HASH.equals(hash);
        return new Image(verified?null:hash,gcz ? new Gcz(ch) : offset -> read(ch,offset,4).getInt());
    }
    private static ByteBuffer read(FileChannel ch,long pos,int n) throws IOException {
        ByteBuffer buf=ByteBuffer.allocate(n);
        ch.position(pos);
        while(buf.hasRemaining()) check(ch.read(buf)>0,"无法读取游戏，请重新选择本机文件。");
        buf.flip();
        return buf;
    }
    private static final class Gcz implements Disc {
        final FileChannel ch;
        final long[] ptr;
        final int base,bs;
        ByteBuffer block;
        int cached=-1;
        Gcz(FileChannel ch) throws IOException {
            this.ch=ch;
            ByteBuffer h=read(ch,0,32).order(ByteOrder.LITTLE_ENDIAN);
            check(h.getInt(0)==0xb10bc001,"不是 GCZ 文件。");
            bs=h.getInt(24);
            int n=h.getInt(28);
            check(bs>=512 && bs<=1048576 && bs%4==0 && n>0 && n<=3000000,"GCZ 分块异常。");
            ptr=new long[n+1];
            base=32+12*n;
            read(ch,32,n*8).order(ByteOrder.LITTLE_ENDIAN).asLongBuffer().get(ptr,0,n);
            ptr[n]=h.getLong(8);
        }
        @Override public int word(int offset) throws IOException {
            int i=offset/bs;
            check(i>=0 && i<ptr.length-1,"GCZ 数据不完整。");
            if(cached!=i) {
                long start=ptr[i]&Long.MAX_VALUE, end=ptr[i+1]&Long.MAX_VALUE;
                check(end>start && end-start<=bs && end<=ch.size()-base,"GCZ 偏移异常。");
                block=read(ch,base+start,(int)(end-start));
                if(ptr[i]>=0) {
                    byte[] buf=new byte[bs];
                    try(DataInputStream in=new DataInputStream(new InflaterInputStream(new ByteArrayInputStream(block.array())))){
                        in.readFully(buf);
                    }
                    block=ByteBuffer.wrap(buf);
                }
                check(block.remaining()==bs,"GCZ 数据块不完整。");
                cached=i;
            }
            return block.getInt(offset%bs);
        }
    }
    static void word(OutputStream out,int v)throws IOException{
        out.write('0');out.write('x');
        for(int i=28;i>=0;i-=4)out.write("0123456789ABCDEF".charAt((v>>>i)&15));
    }
    static String generate(Image image,InputStream recipe,File output,Edition edition,Confirmation ask)throws Exception{
        Disc disc=image.authorize(ask);
        // Modified main.dol words can change the output. Always pin the recipe independently.
        String expected=edition==Edition.PLUS ? "0bd3f557a0d6e89279bbd6ad48b57abc557262fd88458f973a7f42acdbcaed9d"
                                              : "491a4fb0be15ad721a8d1800528e5a455fe4aedc47b0abe0be99d92ef2e4c85d";
        MessageDigest ops=MessageDigest.getInstance("SHA-256"), config=MessageDigest.getInstance("SHA-256");
        int count=0,fromDisc=0,addr=0;
        byte[] kind=":dword:".getBytes("US-ASCII");
        try(DataInputStream in=new DataInputStream(new BufferedInputStream(new DigestInputStream(new GZIPInputStream(recipe,65536),ops),65536));
            OutputStream out=new BufferedOutputStream(new DigestOutputStream(new FileOutputStream(output),config),65536)){
            check(in.readInt()==0x46453941,"补丁格式不符。");
            for(int op;(op=in.readUnsignedByte())!=255;){
                if(op==0){
                    byte[] row=new byte[in.readUnsignedShort()];in.readFully(row);out.write(row);
                    continue;
                }
                check(op<=3,"未知补丁格式。");
                addr+=in.readInt();
                word(out,addr);out.write(kind);word(out,in.readInt());
                if(op!=1){
                    int val=in.readInt();
                    if(op==3){val=disc.word(val);fromDisc++;}
                    out.write(':');word(out,val);
                }
                out.write(10);count++;
            }
            check(in.read()==-1 && count==edition.count && fromDisc==edition.guards,"补丁数据不完整。");
        }
        String hash=hex(config.digest());
        check(expected.equals(hex(ops.digest())) && (image.risk!=null || edition.hash.equals(hash)),"补丁校验失败。");
        try(InputStream in=new FileInputStream(output)){
            check(hash.equals(digest(in,edition.size)),"生成结果不匹配，尚未写入 Dolphin。");
        }
        return hash;
    }
    private Patch(){}
}

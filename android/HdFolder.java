package org.fe9rekindled.installer;

import android.content.*;
import android.database.Cursor;
import android.graphics.*;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;
import java.io.*;
import java.security.*;
import java.util.*;
import static org.fe9rekindled.installer.Patch.check;

/** One-shot access to the official texture tree. Never uses the GameSettings
 * grant to guess paths outside that tree. Existing documents are read-only. */
final class HdFolder implements Hd.Files {
    static final String ROOT="root/Load/Textures/GFEJ01";
    private final ContentResolver cr;
    private final Uri tree;
    private final Map<String,Uri> files=new HashMap<>();
    private final File cache;
    private final Map<String,File> outputs=new LinkedHashMap<>();
    private HdFolder(Context context,Uri uri)throws Exception{
        cr=context.getContentResolver();tree=uri;cache=context.getCacheDir();
        check(Store.AUTH.equals(tree.getAuthority())&&DocumentsContract.isTreeUri(tree)&&
            ROOT.equals(DocumentsContract.getTreeDocumentId(tree)),
            "请选择官方 Dolphin Emulator → Load → Textures → GFEJ01。");
    }
    private Uri doc(String id){return DocumentsContract.buildDocumentUriUsingTree(tree,id);}
    private void scan(String id)throws Exception{
        ArrayList<String> children=new ArrayList<>();
        Uri list=DocumentsContract.buildChildDocumentsUriUsingTree(tree,id);
        try(Cursor c=cr.query(list,new String[]{Document.COLUMN_DISPLAY_NAME,
            Document.COLUMN_DOCUMENT_ID,Document.COLUMN_MIME_TYPE},null,null,null)){
            check(c!=null,"无法读取高清包。");
            while(c.moveToNext()){
                String name=c.getString(0),path=c.getString(1);
                check(name!=null&&!name.contains("/")&&!name.equals(".")&&!name.equals("..")&&
                    (id+"/"+name).equals(path),"纹理目录结构异常。");
                check(!id.equals(ROOT)||!Hd.DIR.equalsIgnoreCase(name),"已有补充目录，未覆盖。重新生成前请移出 "+Hd.DIR);
                if(Document.MIME_TYPE_DIR.equals(c.getString(2))){children.add(path);continue;}
                name=name.toLowerCase(Locale.ROOT);
                if(!name.endsWith(".png")&&!name.endsWith(".dds"))continue;
                String key=name.substring(0,name.length()-4).replace("_m_","_");
                files.put(key,files.containsKey(key)||!name.endsWith(".png")?null:doc(path));
            }
        }
        for(String sub:children)scan(sub);
    }
    public boolean exists(String key){return files.containsKey(key);}
    public Hd.Pixels load(String key,int w,int h)throws IOException{
        Uri file=files.get(key);
        if(file==null)return null;
        BitmapFactory.Options opt=new BitmapFactory.Options();
        opt.inJustDecodeBounds=true;
        try(InputStream input=cr.openInputStream(file)){BitmapFactory.decodeStream(input,null,opt);}
        if(!"image/png".equals(opt.outMimeType)||!Hd.valid(opt.outWidth,opt.outHeight,w,h))return null;
        opt.inJustDecodeBounds=false;opt.inScaled=false;opt.inPremultiplied=false;
        opt.inPreferredConfig=Bitmap.Config.ARGB_8888;
        try(InputStream input=cr.openInputStream(file)){
            Bitmap image=BitmapFactory.decodeStream(input,null,opt);
            if(image==null)return null;
            try{
                if(!Hd.valid(image.getWidth(),image.getHeight(),w,h))return null;
                Hd.Pixels result=new Hd.Pixels(image.getWidth(),image.getHeight());
                image.getPixels(result.data,0,result.w,0,0,result.w,result.h);
                return result;
            }finally{image.recycle();}
        }
    }
    public void save(String key,Hd.Pixels image)throws IOException{
        File file=File.createTempFile("fe9hd",".tmp",cache);
        outputs.put(key,file);
        Bitmap png=Bitmap.createBitmap(image.w,image.h,Bitmap.Config.ARGB_8888);
        try(FileOutputStream stream=new FileOutputStream(file)){
            png.setPremultiplied(false);
            png.setPixels(image.data,0,image.w,0,0,image.w,image.h);
            check(png.compress(Bitmap.CompressFormat.PNG,100,stream),"PNG 写入失败。");
        }finally{png.recycle();}
    }
    private void publish()throws Exception{
        if(outputs.isEmpty())return;
        files.clear();scan(ROOT);
        for(String key:outputs.keySet())check(!exists(key),"高清包发生变化，未覆盖。");
        String folder=ROOT+"/"+Hd.DIR;
        Uri parent=DocumentsContract.createDocument(cr,doc(ROOT),Document.MIME_TYPE_DIR,Hd.DIR);
        check(parent!=null&&parent.equals(doc(folder)),"无法新建独立补充目录。");
        byte[] buf=new byte[65536];
        for(Map.Entry<String,File> row:outputs.entrySet()){
            String name=row.getKey()+".png",tmp="pending-"+UUID.randomUUID()+".tmp";
            Uri dest=DocumentsContract.createDocument(cr,parent,"application/octet-stream",tmp);
            check(dest!=null&&dest.equals(doc(folder+"/"+tmp)),"新增文件失败。");
            MessageDigest digest=MessageDigest.getInstance("SHA-256");
            try(InputStream src=new FileInputStream(row.getValue());OutputStream out=cr.openOutputStream(dest,"wt")){
                check(out!=null,"高清目录不可写。");
                for(int n;(n=src.read(buf))!=-1;){out.write(buf,0,n);digest.update(buf,0,n);}
            }
            byte[] expected=digest.digest();
            try(InputStream src=cr.openInputStream(dest)){
                check(src!=null,"纹理无法回读。");
                for(int n;(n=src.read(buf))!=-1;)digest.update(buf,0,n);
            }
            check(Arrays.equals(expected,digest.digest()),"纹理回读失败。");
            try(Cursor c=cr.query(DocumentsContract.buildChildDocumentsUriUsingTree(tree,folder),
                    new String[]{Document.COLUMN_DISPLAY_NAME},null,null,null)){
                check(c!=null,"无法核对文件名。");
                while(c.moveToNext())check(!name.equalsIgnoreCase(c.getString(0)),"出现同名文件，已停止。");
            }
            check(doc(folder+"/"+name).equals(DocumentsContract.renameDocument(cr,dest,name)),"高清文件改名失败。");
        }
    }
    static String generate(Context ctx,Uri uri)throws Exception{
        HdFolder folder=new HdFolder(ctx,uri);
        try{
            folder.scan(ROOT);
            String msg=Hd.run(ctx.getAssets().open("hd.gz"),folder);
            folder.publish();
            return msg;
        }finally{for(File file:folder.outputs.values())file.delete();}
    }
}

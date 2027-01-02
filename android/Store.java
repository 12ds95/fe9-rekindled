package org.fe9rekindled.installer;

import android.content.*;
import android.database.Cursor;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;
import java.io.*;
import java.util.UUID;
import org.fe9rekindled.installer.Patch.Edition;
import static org.fe9rekindled.installer.Patch.check;

/** Never overwrite an existing file. Work only through an official GameSettings tree grant. */
final class Store {
    static final String PKG="org.dolphinemu.dolphinemu", AUTH=PKG+".user";
    static final String DIR="root/GameSettings", FILE="GFEJ01.ini";
    private final Uri parent, tree;
    private final ContentResolver cr;
    private final SharedPreferences prefs;
    Store(Context ctx,Uri tree)throws Exception{
        this.tree=tree;
        this.cr=ctx.getContentResolver();
        this.prefs=ctx.getSharedPreferences("install",0);
        check(tree!=null && AUTH.equals(tree.getAuthority()) &&
              DocumentsContract.isTreeUri(tree) && DIR.equals(DocumentsContract.getTreeDocumentId(tree)),
              "目录不对。点左上角菜单，选官方 Dolphin Emulator → GameSettings。");
        parent=DocumentsContract.buildDocumentUriUsingTree(tree,DIR);
        try(Cursor c=cr.query(parent,new String[]{Document.COLUMN_DISPLAY_NAME,Document.COLUMN_FLAGS},null,null,null)){
            check(c!=null && c.moveToFirst() && "GameSettings".equals(c.getString(0)) &&
                  (c.getInt(1)&Document.FLAG_DIR_SUPPORTS_CREATE)!=0,"请先打开官方 Dolphin 首页，再重新连接目录。");
        }
    }
    private Uri find(String name)throws Exception{
        Uri list=DocumentsContract.buildChildDocumentsUriUsingTree(tree,DIR);
        try(Cursor c=cr.query(list,new String[]{Document.COLUMN_DISPLAY_NAME,Document.COLUMN_DOCUMENT_ID,Document.COLUMN_MIME_TYPE},null,null,null)){
            check(c!=null,"目录读取失败。");
            while(c.moveToNext()) if(name.equalsIgnoreCase(c.getString(0))){
                check(name.equals(c.getString(0)) && (DIR+"/"+name).equals(c.getString(1)) &&
                      !Document.MIME_TYPE_DIR.equals(c.getString(2)),"存在同名文件或文件夹，已停止。");
                return DocumentsContract.buildDocumentUriUsingTree(tree,c.getString(1));
            }
        }
        return null;
    }
    private void verify(Uri file,Edition edition,String hash)throws Exception{
        check(file!=null,"未找到配置，请核对目录。");
        try(InputStream in=cr.openInputStream(file)){
            check(in!=null && hash.equals(Patch.digest(in,edition.size)),
                "已有其他配置或内容已变化。助手不会覆盖或删除它。");
        }
    }
    private void move(String from,String to)throws Exception{
        Uri src=find(from);
        check(src!=null && find(to)==null,"文件已变化，停止操作。");
        Uri dest=DocumentsContract.renameDocument(cr,src,to);
        check(dest!=null && dest.equals(find(to)) && find(from)==null,"文件改名失败，请检查目录。");
    }
    private void remove(String name)throws Exception{
        Uri file=find(name);
        if(file!=null)check(DocumentsContract.deleteDocument(cr,file) && find(name)==null,"文件移除失败，请重试。");
    }
    Edition current(){
        // Version 0.1 tracked ownership only and could install Full only.
        return prefs.getBoolean("mine",false)?Edition.stored(prefs.getString("edition","FULL")):null;
    }
    // Existing installs only stored the edition. A modified image may supply different guard words.
    private String hash(String key,Edition edition){
        return edition==null?null:prefs.getString(key,edition.hash);
    }
    private void record(Edition edition,String hash)throws Exception{
        check(prefs.edit().putBoolean("mine",edition!=null)
            .putString("installedHash",hash).putString("edition",edition==null?null:edition.key()).commit(),"无法记录安装结果。");
    }
    // Recover after an interrupted SAF rename. Only an exact known target can commit.
    private void recover()throws Exception{
        String name=prefs.getString("tmp",null);
        if(name==null)return;
        check(name.matches("FE9-[0-9a-f-]{36}[.]tmp"),"临时记录异常。");
        String old=name+".bak";
        String next=prefs.getString("next",null);
        if(next!=null){
            Edition desired=Edition.stored(next);
            String previous=prefs.getString("previous",null);
            Edition prior=previous==null?null:Edition.stored(previous);
            String before=hash("previousHash",prior),after=hash("nextHash",desired);
            boolean backed=find(old)!=null;
            if(backed){
                check(prior!=null,"备份记录异常。");
                verify(find(old),prior,before);
            }
            if(find(FILE)==null && backed){
                move(old,FILE);
                verify(find(FILE),prior,before);
                record(prior,before);
            }else if(find(FILE)==null)record(null,null);
            else if(find(name)==null && (backed || prior==null || current()==desired)){
                verify(find(FILE),desired,after);
                record(desired,after);
                if(backed)remove(old);
            }else{
                check(!backed && prior!=null,"目录已变化，请检查备份。");
                verify(find(FILE),prior,before);
                record(prior,before);
            }
        }
        remove(name);
        check(prefs.edit().remove("tmp").remove("next").remove("previous").remove("previousHash").remove("nextHash").commit(),"无法更新安装记录。");
    }
    Edition installed()throws Exception{
        recover();
        Uri file=find(FILE);
        if(file==null){
            if(current()!=null)record(null,null);
            return null;
        }
        Edition edition=current();
        check(edition!=null,"已有配置，未更改。请用原安装方式管理。");
        verify(file,edition,hash("installedHash",edition));
        return edition;
    }
    void install(File ini,Edition edition,String digest)throws Exception{
        Edition prior=installed();
        String before=hash("installedHash",prior);
        if(prior==edition && digest.equals(before))return;
        String name="FE9-"+UUID.randomUUID()+".tmp";
        String old=name+".bak";
        check(find(name)==null && find(old)==null && prefs.edit().putString("tmp",name)
            .putString("previousHash",before).putString("nextHash",digest)
            .putString("next",edition.key()).putString("previous",prior==null?null:prior.key())
            .commit(),"无法记录安装进度。");
        try{
            Uri tmp=DocumentsContract.createDocument(cr,parent,"application/octet-stream",name);
            check(tmp!=null && tmp.equals(find(name)),"临时文件创建失败。");
            try(InputStream in=new FileInputStream(ini);OutputStream out=cr.openOutputStream(tmp,"wt")){
                check(out!=null,"目录不可写。");
                byte[] b=new byte[65536];
                for(int n;(n=in.read(b))!=-1;)out.write(b,0,n);
            }
            verify(tmp,edition,digest);
            if(prior!=null){
                verify(find(FILE),prior,before);
                move(FILE,old);
            }
            move(name,FILE);
        }finally{recover();}
        check(installed()==edition && digest.equals(hash("installedHash",edition)),"未能确认安装。");
    }
    void restore()throws Exception{
        check(installed()!=null,"没有助手安装的配置。");
        remove(FILE);
        check(installed()==null,"未能确认恢复结果。");
    }
}

package org.fe9rekindled.installer;

import android.content.*;
import android.database.Cursor;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;
import java.io.*;
import java.util.UUID;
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
    private void verify(Uri file)throws Exception{
        check(file!=null,"未找到配置，请核对目录。");
        try(InputStream in=cr.openInputStream(file)){
            check(in!=null && Patch.FULL.equals(Patch.digest(in,11491727)),
                "检测到其他配置或内容已变化。助手不会覆盖或删除它。");
        }
    }
    private void cleanTemp()throws Exception{
        String name=prefs.getString("tmp",null);
        if(name==null)return;
        check(name.matches("FE9-[0-9a-f-]{36}[.]tmp"),"临时记录异常。");
        Uri tmp=find(name);
        if(tmp!=null){
            check(DocumentsContract.deleteDocument(cr,tmp) && find(name)==null,"请检查临时文件。");
        }
        check(prefs.edit().remove("tmp").commit(),"无法更新安装记录。");
    }
    boolean installed()throws Exception{
        cleanTemp();
        Uri file=find(FILE);
        if(file==null){
            check(prefs.edit().remove("mine").commit(),"无法更新记录。");
            return false;
        }
        verify(file);
        check(prefs.getBoolean("mine",false),"已有相同配置，未更改。请用原安装方式管理。");
        return true;
    }
    void install(File ini)throws Exception{
        if(installed())return;
        String name="FE9-"+UUID.randomUUID()+".tmp";
        check(find(name)==null && prefs.edit().putString("tmp",name).commit(),"无法记录安装进度。");
        try{
            Uri tmp=DocumentsContract.createDocument(cr,parent,"application/octet-stream",name);
            check(tmp!=null && tmp.equals(find(name)),"临时文件创建失败。");
            try(InputStream in=new FileInputStream(ini);OutputStream out=cr.openOutputStream(tmp,"wt")){
                check(out!=null,"目录不可写。");
                byte[] b=new byte[65536];
                for(int n;(n=in.read(b))!=-1;)out.write(b,0,n);
            }
            verify(tmp);
            check(find(FILE)==null && prefs.edit().putBoolean("mine",true).commit(),"目标已变化，停止安装。");
            Uri result=DocumentsContract.renameDocument(cr,tmp,FILE);
            check(result!=null && result.equals(find(FILE)) && find(name)==null,"文件改名失败，请检查目录。");
            verify(result);
        }finally{cleanTemp();}
    }
    void restore()throws Exception{
        check(installed(),"没有助手安装的配置。");
        Uri file=find(FILE);
        verify(file);
        check(DocumentsContract.deleteDocument(cr,file) && !installed(),"未能确认恢复结果。");
    }
}

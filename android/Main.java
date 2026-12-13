package org.fe9rekindled.installer;

import android.app.*;
import android.os.*;
import android.net.Uri;
import android.content.*;
import android.content.pm.*;
import android.provider.DocumentsContract;
import android.widget.*;
import android.view.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.util.Log;
import java.io.*;
import java.security.MessageDigest;
import java.util.concurrent.*;
import static org.fe9rekindled.installer.Patch.check;
import static org.fe9rekindled.installer.Store.*;

public final class Main extends Activity {
    private static final String CERT="8e7556d64ce8f7f15e36c4b3380aab0e326431146f9b26d2adee35326951fcab";
    private static final String TAG="Rekindled";
    private static final ExecutorService queue=Executors.newSingleThreadExecutor();
    private static final int INK=0xff112942, SOFT=0xff496075, TEAL=0xff006b69, SKY=0xffe0f3f1;
    private SharedPreferences prefs;
    private ContentResolver cr;
    private TextView status;
    private Button game,dir,install,open,restore;
    private boolean busy,valid;
    private int dp(int x){return Math.round(x*getResources().getDisplayMetrics().density);}
    private LinearLayout column;
    private TextView label(String s,int size,int color,boolean bold){
        TextView v=new TextView(this);v.setText(s);v.setTextSize(size);v.setTextColor(color);
        if(bold)v.setTypeface(Typeface.DEFAULT_BOLD);
        v.setPadding(0,dp(6),0,dp(6));v.setLineSpacing(dp(2),1);
        column.addView(v);return v;
    }
    private Button button(String s,boolean primary,Runnable action){
        Button b=new Button(this);b.setText(s);b.setAllCaps(false);b.setTextSize(16);
        b.setTextColor(primary?Color.WHITE:INK);
        GradientDrawable bg=new GradientDrawable();bg.setCornerRadius(dp(13));bg.setColor(primary?TEAL:SKY);
        b.setBackground(bg);b.setOnClickListener(v->action.run());
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,dp(52));lp.topMargin=dp(10);
        column.addView(b,lp);return b;
    }
    private void gate()throws Exception{
        PackageManager pm=getPackageManager();
        PackageInfo p=pm.getPackageInfo(PKG,PackageManager.GET_SIGNING_CERTIFICATES);
        Signature[] sig=p.signingInfo.getApkContentsSigners();
        check(sig.length==1 && CERT.equals(Patch.hex(MessageDigest.getInstance("SHA-256").digest(sig[0].toByteArray()))),
            "官方签名不匹配，已停止。");
        check("2609b".equals(p.versionName) && p.getLongVersionCode()==43134,
            "当前 Dolphin "+p.versionName+"。此测试版仅支持官方 2609b。");
        ProviderInfo provider=pm.resolveContentProvider(AUTH,0);
        check(provider!=null && PKG.equals(provider.packageName),"未找到官方文件入口，请先启动 Dolphin。");
    }
    private Uri saved(String key){
        String s=prefs.getString(key,null);return s==null?null:Uri.parse(s);
    }
    private void remember(String key,Uri uri,int flags)throws Exception{
        Uri prev=saved(key);
        cr.takePersistableUriPermission(uri,flags);
        check(prefs.edit().putString(key,uri.toString()).commit(),"无法保存授权。");
        if(prev!=null&&!prev.equals(uri))try{cr.releasePersistableUriPermission(prev,flags);}catch(SecurityException ignored){}
    }
    private void refresh(){
        boolean g=saved("game")!=null, d=saved("dir")!=null;
        boolean ours=prefs.getBoolean("mine",false);
        game.setText(g?"1   已选游戏 · 重新选择":"1   选择游戏 GCZ");
        dir.setText(d?"2   已连接 · 重选 GameSettings":"2   连接 Dolphin");
        install.setText(ours?"重新校验":"一键安装");
        restore.setVisibility(ours?View.VISIBLE:View.GONE);
        for(Button b:new Button[]{game,dir,install,restore,open}){
            boolean enabled=valid&&!busy&&(b!=install||(g&&d));
            b.setEnabled(enabled);b.setAlpha(enabled?1f:.48f);
        }
    }
    public void onCreate(Bundle state){
        super.onCreate(state);
        prefs=getSharedPreferences("install",0);cr=getContentResolver();
        getWindow().setStatusBarColor(INK);
        ScrollView scroll=new ScrollView(this);scroll.setBackgroundColor(0xfff7f9fc);
        column=new LinearLayout(this);column.setOrientation(LinearLayout.VERTICAL);
        column.setPadding(dp(22),dp(22),dp(22),dp(28));scroll.addView(column);setContentView(scroll);
        label("FE9   /   REKINDLED      +      dev175",13,TEAL,true);
        label("苍炎再燃",30,INK,true);
        label("完整改版   ·   官方 Dolphin 2609b",16,INK,true);
        label("先在游戏内存档并停止模拟，打开一次 Dolphin 首页。请保留改版前的普通存档。",14,SOFT,false);
        game=button("",false,()->choose(1));
        label("选择未修改的汉化 V1.2 文件，镜像只读。",13,SOFT,false);
        dir=button("",false,()->choose(2));
        label("从左上角菜单进入 Dolphin Emulator → GameSettings，再点「使用此文件夹」。",13,SOFT,false);
        install=button("",true,()->work(this::install));
        status=label("",15,TEAL,true);status.setPadding(0,dp(14),0,dp(6));status.setAccessibilityLiveRegion(1);
        open=button("打开官方 Dolphin",false,this::openDolphin);
        restore=button("恢复安装前的配置",false,()->new AlertDialog.Builder(this)
            .setMessage("请先停止模拟。仅移除本助手写入的配置，不会恢复存档内的变化。")
            .setNegativeButton("取消",null).setPositiveButton("确认恢复",(d,w)->work(()->{
                new Store(this,saved("dir")).restore();info("已恢复，确认配置已移除。");})).show());
        label("本机测试版  ·  仅适用于没有自定义 GFEJ01.ini 的设备。同 ID 游戏共用配置。卸载助手前如需还原，请先点恢复。",13,SOFT,false);
        try{
            gate(); valid=true; info("官方版本与签名匹配。");
            Log.i(TAG,"2609b/43134 signature+provider OK uid="+android.os.Process.myUid());
        }catch(Exception e){fail(e);}
        refresh();
        if(valid && saved("dir")!=null)work(()->{
            boolean found=new Store(this,saved("dir")).installed();
            info(found?"已核对安装配置。请从普通存档开始。":"已连接官方 GameSettings。");
        });
    }
    private void info(String s){
        Log.i(TAG,s);
        runOnUiThread(()->{status.setTextColor(TEAL);status.setText(s);});
    }
    private void fail(Exception e){
        String s=e instanceof PackageManager.NameNotFoundException?"请先安装官方 Dolphin 2609b。":
            e instanceof SecurityException?"无法访问文件。请打开官方 Dolphin，再重新选择文件或目录。":
            e instanceof IOException?e.getMessage():"操作未完成。请打开官方 Dolphin，再检查文件和目录。";
        Log.w(TAG,"Stopped "+e.getClass().getSimpleName());
        runOnUiThread(()->{status.setTextColor(0xffa03823);status.setText(s);});
    }
    interface Task{void run()throws Exception;}
    private void work(Task task){
        if(busy)return;
        busy=true;refresh();
        queue.execute(()->{
            try{gate();task.run();}catch(Exception e){fail(e);}
            finally{runOnUiThread(()->{busy=false;refresh();});}
        });
    }
    private void choose(int k){
        try{
            gate();
            Intent i=new Intent(k==1?Intent.ACTION_OPEN_DOCUMENT:Intent.ACTION_OPEN_DOCUMENT_TREE);
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
            if(k==1)i.setType("*/*").addCategory(Intent.CATEGORY_OPENABLE);
            else{
                i.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION|Intent.FLAG_GRANT_PREFIX_URI_PERMISSION);
                i.putExtra(DocumentsContract.EXTRA_INITIAL_URI,DocumentsContract.buildDocumentUri(AUTH,DIR));
            }
            startActivityForResult(i,k);
        }catch(Exception e){fail(e);}
    }
    public void onActivityResult(int k,int result,Intent data){
        super.onActivityResult(k,result,data);
        if(result!=RESULT_OK||data==null||data.getData()==null){info("已取消，未更改配置。");return;}
        Uri uri=data.getData();
        work(()->{
            int flags=k==1?1:3;
            check((data.getFlags()&flags)==flags,"授权不足，请重新选择。");
            if(k==1){
                info("正在核对完整游戏文件…");
                try(ParcelFileDescriptor fd=cr.openFileDescriptor(uri,"r");
                    FileInputStream in=new FileInputStream(fd.getFileDescriptor())){Patch.verify(in);}
                remember("game",uri,flags);
                info("汉化 V1.2 校验通过。");
            }else{
                Store target=new Store(this,uri);
                boolean exists=target.installed();
                remember("dir",uri,flags);
                info(exists?"安装配置已核对。":"已连接官方 GameSettings。");
            }
        });
    }
    private void install()throws Exception{
        Store target=new Store(this,saved("dir"));
        File temp=File.createTempFile("fe9",".ini",getCacheDir());
        try{
            info("正在校验 GCZ…");
            try(ParcelFileDescriptor fd=cr.openFileDescriptor(saved("game"),"r");
                FileInputStream in=new FileInputStream(fd.getFileDescriptor());
                InputStream ops=getAssets().open("ops.gz")){
                Patch.verify(in);
                info("正在生成完整改版配置…");
                Patch.generate(in,ops,temp);
            }
            gate();info("正在写入并回读核对…");
            target.install(temp);
            check(target.installed(),"未能确认安装。");
            Log.i(TAG,"verified "+Patch.FULL);
            info("配置已核对。请在 Dolphin 打开同一份 GCZ，勿读取旧即时档。");
        }finally{temp.delete();}
    }
    private void openDolphin(){
        try{
            gate();Intent i=getPackageManager().getLaunchIntentForPackage(PKG);
            check(i!=null,"无法打开 Dolphin。");startActivity(i);
        }catch(Exception e){fail(e);}
    }
}

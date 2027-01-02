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
import org.fe9rekindled.installer.Patch.Edition;
import static org.fe9rekindled.installer.Store.*;

public final class Main extends Activity {
    private static final String CERT="8e7556d64ce8f7f15e36c4b3380aab0e326431146f9b26d2adee35326951fcab";
    private static final String TAG="Rekindled";
    private static final ExecutorService queue=Executors.newSingleThreadExecutor();
    private static final int INK=0xff112942, SOFT=0xff496075, TEAL=0xff006b69, SKY=0xffe0f3f1;
    private SharedPreferences prefs;
    private ContentResolver cr;
    private TextView status;
    private Button game,dir,install,open,restore,hd;
    private boolean busy,valid;
    private final Patch.Consent consent=new Patch.Consent();
    private RadioButton plus,full;
    private TextView version;
    private volatile long accepted=-1;
    private Edition selected(){return plus.isChecked()?Edition.PLUS:Edition.FULL;}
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
        b.setBackground(bg);b.setOnClickListener(v->{
            if(v==game || !consent.blocked())action.run();
            else showWarning(null);
        });
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,dp(52));lp.topMargin=dp(10);
        column.addView(b,lp);return b;
    }
    private PackageInfo gate()throws Exception{
        PackageManager pm=getPackageManager();
        PackageInfo p=pm.getPackageInfo(PKG,PackageManager.GET_SIGNING_CERTIFICATES);
        Signature[] sig=p.signingInfo.getApkContentsSigners();
        check(sig.length==1 && CERT.equals(Patch.hex(MessageDigest.getInstance("SHA-256").digest(sig[0].toByteArray()))),
            "官方签名不匹配，已停止。");
        ProviderInfo provider=pm.resolveContentProvider(AUTH,0);
        check(provider!=null && PKG.equals(provider.packageName),"未找到官方文件入口，请先启动 Dolphin。");
        return p;
    }
    private void startInstall(){
        try{
            PackageInfo p=gate();
            long code=p.getLongVersionCode();
            Edition edition=selected();
            if(Patch.needsConfirmation(code)){
                new AlertDialog.Builder(this).setTitle("跳过版本检查？")
                    .setMessage("当前 "+p.versionName+" ("+code+") 低于 9R 实测的 2609b (43134)，兼容性未知。仅对本次安装跳过版本检查，仍校验签名、目录和游戏镜像。")
                    .setNegativeButton("取消",null)
                    .setPositiveButton("跳过并继续",(d,w)->{accepted=code;work(()->install(edition));}).show();
            }else work(()->install(edition));
        }catch(Exception e){fail(e);}
    }
    private void checkVersion()throws Exception{
        long code=gate().getLongVersionCode();
        check(!Patch.needsConfirmation(code)||accepted==code,"版本发生变化，请重新确认。");
    }
    private Uri saved(String key){
        String s=prefs.getString(key,null);return s==null?null:Uri.parse(s);
    }
    private void remember(String key,Uri uri,int flags,String risk)throws Exception{
        Uri prev=saved(key);
        cr.takePersistableUriPermission(uri,flags);
        SharedPreferences.Editor edit=prefs.edit().putString(key,uri.toString());
        if(key.equals("game"))edit.putString("imageRisk",risk);
        check(edit.commit(),"无法保存授权。");
        if(prev!=null&&!prev.equals(uri))try{cr.releasePersistableUriPermission(prev,flags);}catch(SecurityException ignored){}
    }
    private void refresh(){
        boolean g=saved("game")!=null, d=saved("dir")!=null;
        boolean ours=prefs.getBoolean("mine",false);
        game.setText(g?"1   已选游戏 · 重新选择":"1   选择游戏镜像");
        dir.setText(d?"2   已连接 · 重选 GameSettings":"2   连接 Dolphin");
        String current=prefs.getString("edition","FULL");
        plus.setEnabled(!busy);full.setEnabled(!busy);
        install.setText(!ours?"安装"+selected().title:current.equals(selected().key())?
            "重新校验"+selected().title:"切换到"+selected().title);
        hd.setEnabled(valid&&!busy&&ours&&full.isChecked()&&current.equals(Edition.FULL.key()));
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
        label("FE9   /   REKINDLED      +      dev198",13,TEAL,true);
        label("苍炎再燃",30,INK,true);
        version=label("官方 Dolphin · 正在检查",14,INK,true);
        RadioGroup editions=new RadioGroup(this);
        editions.setOrientation(LinearLayout.HORIZONTAL);
        plus=new RadioButton(this);full=new RadioButton(this);
        for(RadioButton b:new RadioButton[]{plus,full}){
            b.setId(View.generateViewId());b.setText(b==plus?"原版增强":"完整改版");b.setTextSize(16);
            editions.addView(b,new RadioGroup.LayoutParams(0,dp(48),1));
        }
        column.addView(editions);
        ("PLUS".equals(prefs.getString("edition","FULL"))?plus:full).setChecked(true);
        consent.select(prefs.getString("imageRisk",null));
        int[] previous={editions.getCheckedRadioButtonId()};
        editions.setOnCheckedChangeListener((g,id)->{
            if(consent.blocked() && id!=previous[0]){
                g.check(previous[0]);showWarning(null);return;
            }
            previous[0]=id;
            refresh();
        });
        label("先在游戏内存档并停止模拟，打开一次 Dolphin 首页。请保留改版前的普通存档。",14,SOFT,false);
        game=button("",false,()->choose(1));
        label("推荐汉化 V1.2 的 GCZ、GCM 或 ISO。镜像只读。",13,SOFT,false);
        dir=button("",false,()->choose(2));
        label("从左上角菜单进入 Dolphin Emulator → GameSettings，再点「使用此文件夹」。",13,SOFT,false);
        install=button("",true,this::startInstall);
        hd=button("生成改版高清补充（可选）",false,()->choose(3));
        label("先装完整改版、停止模拟。已有 2–4× PNG 包时，选择 Dolphin Emulator → Load → Textures → GFEJ01。仅写入独立的 FE9-Rekindled-HD，移出该目录即可停用。",13,SOFT,false);
        status=label("",15,TEAL,true);status.setPadding(0,dp(14),0,dp(6));status.setAccessibilityLiveRegion(1);
        open=button("打开官方 Dolphin",false,this::openDolphin);
        restore=button("恢复安装前的配置",false,()->new AlertDialog.Builder(this)
            .setMessage("请先停止模拟。仅移除本助手写入的配置，不会恢复存档内的变化。")
            .setNegativeButton("取消",null).setPositiveButton("确认恢复",(d,w)->work(()->{
                new Store(this,saved("dir")).restore();info("已恢复，确认配置已移除。");})).show());
        label("双档测试版  ·  仅适用于没有自定义 GFEJ01.ini 的设备。同 ID 游戏共用配置。卸载助手前如需还原，请先点恢复。",13,SOFT,false);
        try{
            PackageInfo p=gate();valid=true;
            long code=p.getLongVersionCode();
            String notice=Patch.needsConfirmation(code)?"低于实测版本，可手动跳过":
                code==Patch.BASE && "2609b".equals(p.versionName)?"仅一加 9R 实测，其他设备理论可用":"未实测，理论可用";
            version.setText("官方 Dolphin "+p.versionName+" · "+notice);
            info("签名和目录入口已核对。");
            Log.i(TAG,p.versionName+"/"+code+" signature+provider OK uid="+android.os.Process.myUid());
        }catch(Exception e){fail(e);}
        refresh();
        if(valid && saved("dir")!=null)work(()->{
            Edition found=new Store(this,saved("dir")).installed();
            info(found!=null?"已核对"+found.title+"配置。请从普通存档开始。":"已连接官方 GameSettings。");
        });
    }
    private void info(String s){
        Log.i(TAG,s);
        runOnUiThread(()->{status.setTextColor(TEAL);status.setText(s);});
    }
    private void fail(Exception e){
        String s=e instanceof PackageManager.NameNotFoundException?"请先安装官方 Dolphin。":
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
            finally{accepted=-1;runOnUiThread(()->{busy=false;refresh();});}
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
                i.putExtra(DocumentsContract.EXTRA_INITIAL_URI,DocumentsContract.buildDocumentUri(AUTH,k==3?HdFolder.ROOT:DIR));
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
            if(k==3){
                gate();
                check(new Store(this,saved("dir")).installed()==Edition.FULL,"请先安装本版完整改版。");
                info("正在读取本地高清包并生成改版纹理…");
                info(HdFolder.generate(this,uri));
            }else if(k==1){
                info("正在核对完整游戏文件…");
                String risk;
                try(ParcelFileDescriptor fd=cr.openFileDescriptor(uri,"r");
                    FileInputStream in=new FileInputStream(fd.getFileDescriptor())){risk=Patch.inspect(in).risk;}
                remember("game",uri,flags,risk);
                runOnUiThread(()->{
                    consent.select(risk);
                    if(consent.blocked())showWarning(null);
                    else info("汉化 V1.2 校验通过。");
                });
            }else{
                Store target=new Store(this,uri);
                Edition exists=target.installed();
                remember("dir",uri,flags,null);
                info(exists!=null?exists.title+"配置已核对。":"已连接官方 GameSettings。");
            }
        });
    }
    // The worker keeps the checked descriptor open through confirmation and generation.
    private CompletableFuture<Boolean> pending;
    private void showWarning(CompletableFuture<Boolean> choice){
        if(isFinishing() || isDestroyed()){if(choice!=null)choice.complete(false);return;}
        pending=choice;
        new AlertDialog.Builder(this).setTitle("镜像未通过校验")
            .setMessage(Patch.WARNING)
            .setNegativeButton("取消",null)
            .setPositiveButton("接受风险",(d,w)->consent.accept())
            .setOnDismissListener(d->{
                if(choice!=null)choice.complete(!consent.blocked());
                if(pending==choice)pending=null;
                if(consent.blocked())info("未接受风险。请重新选择镜像，或点击后续操作再次确认。");
                else if(choice==null)info("已接受此镜像的风险，请继续操作。");
            }).show();
    }
    private boolean confirmImage(String risk)throws Exception{
        CompletableFuture<Boolean> choice=new CompletableFuture<>();
        runOnUiThread(()->{
            if(!consent.needs(risk)){choice.complete(true);return;}
            consent.select(risk);
            showWarning(choice);
        });
        return choice.get();
    }
    @Override protected void onDestroy(){
        if(pending!=null)pending.complete(false);
        super.onDestroy();
    }
    private void install(Edition edition)throws Exception{
        checkVersion();
        Store target=new Store(this,saved("dir"));
        File temp=File.createTempFile("fe9",".ini",getCacheDir());
        try{
            String hash;
            boolean verified;
            info("正在校验游戏镜像…");
            try(ParcelFileDescriptor fd=cr.openFileDescriptor(saved("game"),"r");
                FileInputStream in=new FileInputStream(fd.getFileDescriptor());
                InputStream ops=getAssets().open(edition.asset)){
                Patch.Image image=Patch.inspect(in);
                verified=image.risk==null;
                check(prefs.edit().putString("imageRisk",image.risk).commit(),"无法保存校验结果。");
                info("正在生成"+edition.title+"配置…");
                hash=Patch.generate(image,ops,temp,edition,()->confirmImage(image.risk));
            }
            checkVersion();info("正在写入并回读核对…");
            target.install(temp,edition,hash);
            check(target.installed()==edition,"未能确认安装。");
            Log.i(TAG,"verified configuration "+hash);
            info((verified?"":"镜像未通过校验，已按你的选择继续。")+edition.title+"配置已核对。请在 Dolphin 打开同一份镜像，勿读取旧即时档。");
        }finally{temp.delete();}
    }
    private void openDolphin(){
        try{
            gate();Intent i=getPackageManager().getLaunchIntentForPackage(PKG);
            check(i!=null,"无法打开 Dolphin。");startActivity(i);
        }catch(Exception e){fail(e);}
    }
}

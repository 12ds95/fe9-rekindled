using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;

internal sealed class Installer : Form
{
    readonly TextBox exe = PathBox(), user = PathBox(), game = PathBox();
    readonly RadioButton plus = new(){ Text="原版增强", AutoSize=true, Margin=new(0,8,30,6) };
    readonly RadioButton full = new(){ Text="完整改版", AutoSize=true, Checked=true, Margin=new(0,8,0,6) };
    readonly Label version=Note("Windows 尚未实机验证。桌面参考版本为 macOS 2609a。");
    readonly Label result=Note("请先保存进度并退出 Dolphin。镜像只读，存档与全局设置保持不变。");
    readonly TableLayoutPanel layout=new(){ Dock=DockStyle.Top, AutoSize=true, ColumnCount=2, Padding=new(24,16,24,16) };
    readonly Button install=ActionButton("安装 / 切换"), restore=ActionButton("还原配置"), launch=ActionButton("启动游戏");
    bool busy;
    readonly Patch.Consent consent=new();
    bool Warn()
    {
        var accept=new TaskDialogButton("接受风险");
        var page=new TaskDialogPage {
            Caption=Text, Heading="镜像未通过校验", Text=Patch.Warning, Icon=TaskDialogIcon.Warning,
            Buttons={TaskDialogButton.Cancel,accept}, DefaultButton=TaskDialogButton.Cancel,
            AllowCancel=true
        };
        if(TaskDialog.ShowDialog(this,page)==accept)consent.Accept();
        result.ForeColor=Color.DarkRed;
        result.Text=consent.Blocked?"未接受风险。请重新选择镜像，或点击后续操作再次确认。":"已接受此镜像的风险，请继续操作。";
        return !consent.Blocked;
    }
    bool Ready()
    {
        if(!consent.Blocked)return true;
        Warn();
        return false; // Unlock only. Do not replay the click that reopened the warning.
    }
    async Task SelectImage(string path)
    {
        busy=true;layout.Enabled=false;
        game.Clear();
        result.Text="正在核对完整游戏文件…";
        try{
            string risk=await Task.Run(()=>{using var file=File.OpenRead(path);return Patch.Inspect(file);});
            game.Text=path;
            consent.Select(risk);
            if(consent.Blocked)Warn();
            else{result.ForeColor=Accent;result.Text="汉化 V1.2 校验通过。";}
        }
        catch(Exception e){Error(e);}
        finally{busy=false;layout.Enabled=true;}
    }
    static readonly Color Accent=Color.FromArgb(0,99,93);
    static TextBox PathBox()=>new(){ ReadOnly=true, Dock=DockStyle.Fill, BackColor=Color.White, Margin=new(0,6,12,0) };
    static Label Note(string text)=>new(){Text=text,AutoSize=true,Dock=DockStyle.Fill,Margin=new(0,6,0,6)};
    static Button ActionButton(string text)=>new(){Text=text,AutoSize=true,Padding=new(9,3,9,3),Margin=new(0,1,10,1),FlatStyle=FlatStyle.System};
    void Row(Control c,Control right=null)
    {
        int row=layout.RowCount++;
        layout.RowStyles.Add(new(SizeType.AutoSize));
        layout.Controls.Add(c,0,row);
        if(right!=null)layout.Controls.Add(right,1,row);
        else layout.SetColumnSpan(c,2);
    }
    void Browse(string label, TextBox box, Action choose)
    {
        var b=ActionButton("浏览…");
        b.Click+=(_,_)=>{try{choose();}catch(Exception e){Error(e);}};
        Row(Note(label));Row(box,b);
    }
    void Error(Exception e)
    {
        result.ForeColor=Color.DarkRed;
        result.Text=e is OperationCanceledException?"已取消。":"未完成 · "+e.Message;
    }
    bool Confirm(string message)=>MessageBox.Show(this,message,Text,MessageBoxButtons.YesNo,
        MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)==DialogResult.Yes;
    static void RequireClosed()
    {
        var running=Process.GetProcessesByName("Dolphin");
        foreach(var p in running)p.Dispose();
        if(running.Length>0)throw new IOException("请先保存游戏并完全退出 Dolphin。");
    }
    void Detect(string path)
    {
        exe.Clear();user.Clear();
        string detected=Dolphin.VersionOf(path);
        exe.Text=path;
        version.Text="Dolphin "+(detected??"版本未知")+"  ·  Windows 未实测  ·  "+
            (Dolphin.NeedsConfirmation(detected)?"低于桌面参考版本或无法识别，安装时可跳过版本检查。":
            "理论可用，参考 macOS 实测 2609a。");
        using var key=Registry.CurrentUser.OpenSubKey(@"Software\Dolphin Emulator");
        user.Text=Dolphin.UserDir(Path.GetDirectoryName(path),
            key?.GetValue("LocalUserConfig") is int local && local!=0,
            key?.GetValue("UserConfigPath") as string,
            Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),
            Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData));
    }
    async Task Apply(bool rollback)
    {
        if(busy)return;
        try{
            RequireClosed();
            var settings=new Settings(user.Text);
            string rom=game.Text;
            Edition ed=plus.Checked?Edition.Plus:Edition.Full;
            if(!rollback){
                string v=Dolphin.VersionOf(exe.Text);
                if(!File.Exists(rom))throw new IOException("请选择汉化 V1.2 GCZ、GCM 或 ISO。");
                if(Dolphin.NeedsConfirmation(v) && !Confirm("版本 "+(v??"未知")+" 低于 2609a 或无法识别。兼容性未知。仅本次跳过版本检查？仍会校验游戏镜像和配置。"))return;
            }
            else if(!Confirm("还原安装前的配置？如果原先没有配置，将移除助手安装的文件。存档内的变化不会撤销。\n"+settings.Target))return;
            layout.Enabled=false;busy=true;
            result.Text=rollback?"正在还原…":"正在验证镜像并生成"+ed.Title+"配置…";
            result.ForeColor=Accent;
            bool unverified=false;
            await Task.Run(()=>settings.Apply(rom,rollback?null:ed,
                path=>(bool)Invoke(new Func<bool>(()=>Confirm("发现已有 GFEJ01.ini。先备份再替换？\n备份位置："+path))),
                RequireClosed,risk=>{
                    unverified=true;
                    return (bool)Invoke(new Func<bool>(()=>{
                        if(!consent.Needs(risk))return true;
                        consent.Select(risk);
                        launch.Enabled=false;
                        return Warn();
                    }));
                }));
            result.Text=rollback?"已还原安装前的配置。":"已写入并回读核对"+ed.Title+"。请从普通存档开始。";
            if(unverified)result.Text="镜像未通过校验。"+result.Text;
            launch.Enabled=!rollback;
        }
        catch(Exception e){Error(e);}
        finally{busy=false;layout.Enabled=true;}
    }
    async Task GenerateHd()
    {
        if(busy)return;
        try{
            RequireClosed();
            string folder=user.Text;
            if(!Confirm("仅适用于已装完整改版和自备 PNG 高清包。将单独生成改版纹理，不覆盖已有贴图。请先退出 Dolphin。\n"+folder))return;
            busy=true;layout.Enabled=false;
            result.ForeColor=Accent;result.Text="正在匹配本地高清包并生成改版纹理…";
            result.Text=await Task.Run(()=>HdFolder.Generate(folder,RequireClosed));
        }
        catch(Exception e){Error(e);}
        finally{busy=false;layout.Enabled=true;}
    }
    void OpenGame()
    {
        try{
            RequireClosed();
            if(!new Settings(user.Text).Matches(plus.Checked?Edition.Plus:Edition.Full))throw new IOException("配置已变化，请重新校验。");
            if(!Confirm("使用你信任的 Dolphin 启动所选游戏？\n"+exe.Text+"\n用户目录："+user.Text))return;
            var start=new ProcessStartInfo(exe.Text){UseShellExecute=false,WorkingDirectory=Path.GetDirectoryName(exe.Text)};
            foreach(string a in new[]{"-u",user.Text,"-e",game.Text})start.ArgumentList.Add(a);
            Process.Start(start)?.Dispose();
        }catch(Exception e){Error(e);}
    }
    Installer()
    {
        Text="苍炎再燃  ·  FE9 Rekindled  0.2-dev198";
        Font=new Font("Microsoft YaHei UI",10);
        AutoScaleMode=AutoScaleMode.Dpi;
        StartPosition=FormStartPosition.CenterScreen;
        BackColor=Color.FromArgb(246,249,251);
        ForeColor=Color.FromArgb(17,41,66);
        ClientSize=new(780,718);MinimumSize=new(550,420);
        AutoScroll=true;
        Controls.Add(layout);
        layout.ColumnStyles.Add(new(SizeType.Percent,100));
        layout.ColumnStyles.Add(new(SizeType.AutoSize));
        var title=Note("苍炎再燃   /   Windows 测试版");
        title.Font=new Font(Font.FontFamily,17,FontStyle.Bold);title.ForeColor=Accent;
        Row(title);
        Browse("1    官方 Dolphin.exe",exe,()=>{
            using var d=new OpenFileDialog{Filter="Dolphin.exe|Dolphin.exe"};
            if(d.ShowDialog(this)==DialogResult.OK)Detect(d.FileName);
        });
        Row(version);
        Browse("2    Dolphin 用户目录   ·   使用 -u 时请手动选择",user,()=>{
            using var d=new FolderBrowserDialog{Description="选择包含 Config 和 GameSettings 的目录",ShowNewFolderButton=false};
            if(d.ShowDialog(this)==DialogResult.OK){new Settings(d.SelectedPath);user.Text=d.SelectedPath;}
        });
        Browse("3    火花天龙剑 & 3DM 汉化 V1.2 镜像（GCZ / GCM / ISO）",game,()=>{
            using var d=new OpenFileDialog{Filter="游戏镜像 (*.gcz, *.gcm, *.iso)|*.gcz;*.gcm;*.iso"};
            if(d.ShowDialog(this)==DialogResult.OK)_=SelectImage(d.FileName);
        });
        var modes=new FlowLayoutPanel{AutoSize=true,Dock=DockStyle.Fill};
        foreach(var option in new[]{plus,full}){
            option.AutoCheck=false;
            option.Click+=(_,_)=>{
                if(!Ready())return;
                plus.Checked=option==plus;
                full.Checked=option==full;
            };
        }
        modes.Controls.AddRange([plus,full]);Row(modes);
        Row(Note("原版增强保留原作玩法。完整改版加入技能、角色等改动。同 ID 的游戏共用配置。"));
        var buttons=new FlowLayoutPanel{AutoSize=true,Dock=DockStyle.Fill,Margin=new(0,12,0,6)};
        buttons.Controls.AddRange([install,restore,launch]);Row(buttons);Row(result);
        var hd=ActionButton("生成改版高清补充（可选）");
        hd.Click+=async (_,_)=>{if(Ready())await GenerateHd();};
        hd.Enabled=full.Checked;
        full.CheckedChanged+=(_,_)=>hd.Enabled=full.Checked;
        Row(hd);
        Row(Note("自备 2–4× PNG 包。仅写入 Load\\Textures\\GFEJ01 下的 FE9-Rekindled-HD，移出该文件夹即可停用。"));
        install.Click+=async (_,_)=>{if(Ready())await Apply(false);};
        restore.Click+=async (_,_)=>{if(Ready())await Apply(true);};
        launch.Click+=(_,_)=>{if(Ready())OpenGame();};
        launch.Enabled=false;
        foreach(var box in new[]{exe,user,game})box.TextChanged+=(_,_)=>launch.Enabled=false;
        plus.CheckedChanged+=(_,_)=>launch.Enabled=false;
        FormClosing+=(_,e)=>e.Cancel=busy;
        foreach(string folder in new[]{AppContext.BaseDirectory,Path.Combine(AppContext.BaseDirectory,"Dolphin-x64"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),"Dolphin Emulator")}){
            string candidate=Path.Combine(folder,"Dolphin.exe");
            if(File.Exists(candidate)){
                try{Detect(candidate);}catch(Exception e){Error(e);}
                break;
            }
        }
    }
    [STAThread]
    static void Main()
    {
        using var mutex=new Mutex(true,"FE9-Rekindled-Installer",out bool first);
        if(!first)return;
        ApplicationConfiguration.Initialize();
        Application.Run(new Installer());
    }
}

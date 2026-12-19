# Justin’s ArtVerse

宇宙主题的插画作品集,用 GitHub Pages 免费托管。网站和 Studio 都是英文界面,这份说明用中文写给自己看。

- **网站**:`https://justin9189.github.io/ArtVerse/`
- **Studio(只有你能进的后台)**:`https://justin9189.github.io/ArtVerse/studio/`,网站页脚右下角也有一个不起眼的 “Studio” 入口

---

## 一、第一次设置 Studio(只做一次)

1. 把这次的修改 push 到 GitHub,等 Actions 出现绿色对勾。
2. 打开 `https://justin9189.github.io/ArtVerse/studio/`,会看到 **Set up the Studio** 页面。
3. 按页面上的步骤去 GitHub 创建一个令牌(token):
   - 打开 <https://github.com/settings/personal-access-tokens/new>
   - **Token name**:`ArtVerse Studio`
   - **Expiration**:1 年或 No expiration(过期后在 Studio 解锁页点 **Forgot password or token expired** 重新设置即可)
   - **Repository access**:选 **Only select repositories** → 选 `ArtVerse`
   - **Permissions → Contents**:改成 **Read and write**
   - (可选)**Permissions → Actions**:Read-only,Studio 右上角就能显示网站更新进度
   - 点 **Generate token**,复制 `github_pat_` 开头的那串字符
4. 回到 Studio,粘贴令牌,设一个密码(至少 10 个字符,建议用一句长句子),点 **Finish setup**。

之后在任何设备上(电脑、iPad、手机)打开 Studio,输入密码就能管理作品。

> **安全说明**:令牌会用你的密码加密(AES-256 + 60 万次 PBKDF2)后存进仓库的 `studio-key.json`。没有密码的人拿到这个文件也用不了。令牌只能改这一个仓库,就算泄露也影响不到你的其他东西。密码请不要和其他网站重复。

---

## 二、日常使用 Studio

| 想做的事 | 怎么做 |
|---|---|
| 新建系列 | 左侧 **New collection**,输入名字 |
| 改系列名字或介绍 | 点进系列,直接在大标题和介绍上修改 |
| 写系列故事 | 点进系列,在 **Story** 框里写。段落之间空一行;某一段以 `>` 开头会变成大号引言 |
| 给作品配歌 | 打开 **Artwork details**,在 **Song** 里输入歌名,点 **Find**,从 Apple Music 的搜索结果里点选正确的那首(会自动填成 `歌名 — 歌手`)。也可以不点 Find 直接手写,网站会按名字去找。想让听歌按钮跳到 Spotify 或 YouTube,就把链接贴进 **Song link**。作品卡片上会出现 ♪ 标记 |
| 一次给整个系列配歌 | 点进系列,点 **♪ Find songs**。每件作品会按标题去 Apple Music 搜同名的歌;上面填上歌手(比如 `Ariana Grande`)再点 **Search**,准确很多。勾选正确的,不对的点 **Next** 换一个版本或取消勾选,最后点 **Add songs** |
| 系列歌单 | 点进系列,在 **Playlist link** 里贴 Apple Music、Spotify 或 YouTube 的歌单、专辑或单曲链接,系列页会直接嵌入播放器。如果贴的是 Apple Music **专辑**链接,作品名和专辑里某首歌同名时会自动配上那首歌 |
| 整幅大图 | 打开 **Artwork details**,勾选 **Show full width on the collection page**,作品卡片上会出现 “Plate” 标记 |
| 调整系列顺序 | 鼠标移到左侧系列上,点上下箭头 |
| 上传作品 | 点进系列,点 **Add artwork** 或把图片拖进去,可以一次选很多张 |
| 改作品名 | 直接改作品下方的标题 |
| 改年份、说明,或移到别的系列 | 点作品图片,打开 **Artwork details** |
| 调整作品顺序 | 拖动作品卡片,或点 ‹ › 按钮 |
| 系列封面 | 点作品下方的 ◎ |
| 首页星盘里轮播的作品 | 点作品下方的 ☆(不选的话,自动用最新的 6 幅) |
| 网站名字、自我介绍、联系方式 | 左侧 **Site details** |
| 头像、艺术家宣言、所在城市、工具、经历 | **Site details** 里的 **About section**。经历每行一条,格式是 `2026 — 发生了什么` |

**系列页的排版**:第一段故事放在标题下方,作为带首字下沉的开场;其余段落会穿插在作品之间。勾选了整幅大图的作品会单独占满一屏,背景是这幅画的模糊光晕。如果一幅都没勾选,而且系列里有 4 幅以上作品,封面会自动作为开场大图。

改完后点底部的 **Publish**,大约 1–2 分钟后网站自动更新。一次可以改很多地方,最后统一发布。

**关于图片**:Procreate 导出的大图会在浏览器里先压缩成最长边 3200px 再上传,画质足够网页展示,也不会把仓库撑太大。原图留在你的 iPad 里。支持 JPG、PNG、HEIC、GIF,以及 MP4 动画(45MB 以内)。

---

## 三、不用 Studio 也可以

在电脑上直接改仓库也完全可以,push 之后网站一样会更新:

- `art/<文件夹>/`:每个文件夹是一个系列,图片放进去即可
- `art/<文件夹>/_info.json`:系列名字、介绍、封面、顺序、每幅画的标题(Studio 会自动维护这个文件)
- `site.json`:网站名字、介绍、联系方式、点缀色、首页展示的作品

---

## 四、文件说明

| 文件 | 作用 |
|---|---|
| `index.html` | 网站页面模板 |
| `studio.html` | Studio 页面 |
| `studio-key.json` | Studio 加密后的令牌(第一次设置时自动生成,不要手动改) |
| `scripts/build.py` | 每次 push 时 GitHub 自动运行:压缩图片,提取每幅画的主色,生成网站和分享预览图 `og.jpg` |
| `scripts/fonts/` | 画分享预览图用的字体(Cormorant、Jost,开源 OFL 授权) |
| `.github/workflows/main.yml` | 自动部署流程 |

## 五、网站上的小细节

- **第一次打开**会播放约 3 秒的开场动画,同一个浏览器以后不再播放,点 **Skip** 或按任意键可以跳过。
- **按颜色浏览**:Works 区上方有色谱条和色系按钮,颜色是构建时从每幅画里自动提取的,不用手动填。
- **分享预览图**:把网站链接发到微信、iMessage、Instagram 等地方时,会显示一张 ArtVerse 风格的卡片,用首页星盘的第一幅作品。社交平台会缓存预览,改动后可能要过一段时间才更新。

- **歌曲**:每次构建时,网站会从 Apple 免费的 iTunes 搜索接口查到每首歌的专辑封面、歌手、专辑名和 30 秒试听,并缓存在 `.cache/` 里(GitHub 会在每次构建之间保存它,所以每首歌只查一次)。系列页最后的 **Soundtrack** 会显示专辑封面和黑胶唱片,可以直接试听;大图浏览时下方也有试听按钮。手写的歌名如果写了歌手但没找到对应的歌,就不显示封面,以免配错。
- **About**:有头像时显示在拱形画框里,没有头像时显示一个刻度环和你名字的首字母。作品数、系列数和开始画画的年份是自动算的。

- **Explore(3D 漫游)**:首页的 **Explore in 3D** 按钮或顶部菜单的 **Explore** 会进入 3D 星空,作品按系列分成一个个"星系"。滚轮、拖动或手机上滑可以飞行,`W` / `S` 或方向键也行,底部进度条点哪里就飞到哪里,点作品打开大图,`Esc` 退出。链接 `…/ArtVerse/#/explore` 可以直接进入。
- **页面切换**:进入系列、切换系列、返回首页时,星星会拉成光线,像跃迁一样。
- **全息卡片**:电脑上鼠标在作品上移动,卡片会跟着倾斜,并有一道镭射光泽。
- **天空和月相**:背景色调跟着访客当地时间变化(黎明、白天、黄昏、夜晚),星盘右上角显示今天真实的月相和亮度。
- **手机视差**:倾斜手机时,星空和星盘会分层移动。iPhone 需要先点首页的 **Tilt to look around**,允许使用动作传感器。

- **流星雨**:网站按真实日期知道每年的八大流星雨(象限仪、天琴、宝瓶η、英仙、猎户、狮子、双子、小熊)。流星雨期间流星会明显变多,而且都从同一个辐射点射出;月相下方会写 "Geminids near peak" 之类的提示。
- **对流星许愿**:点中一颗划过的流星,会出现一张小卡片,随机送出一幅作品,点图片就能打开。浏览器会记住你一共接住了几颗星。
- **展览模式**:页脚的 **Exhibition mode**,或系列页的 **▶ Play as an exhibition**,会全屏自动播放作品(每幅约 9 秒,镜头缓慢推近,画面交叉淡入),并保持屏幕常亮,适合在 iPad 或电视上展示。空格暂停,左右键切换,`F` 全屏,`Esc` 退出;手机上左右滑切换。链接 `…/ArtVerse/#/show` 可以直接打开。
- **404 页**:访问不存在的地址时,会显示 "Lost in space" 页面,带回首页的按钮和三幅随机作品。模板是仓库根目录的 `404.html`。
- **动效**:鼠标划过会留下星尘,停下时附近的星星会连成线;关闭、箭头、播放这类圆形按钮会轻轻偏向鼠标;悬停作品时,周围的作品会被"引力"推开;滚动带惯性和轻微拉伸;标题逐词浮现,作品名像信号一样解码出来;作品从远处飞入;大图切换时有 3D 翻页。系统设置里开了"减弱动态效果"的访客会自动看到安静版本。
- **按颜色浏览**:构建时会从每幅作品里找出最多 3 种主要颜色(淡彩也能识别),没有颜色的铅笔稿归到 Graphite。Works 上方的"光谱"里每个光点就是一幅作品,按颜色排列:鼠标扫过会显示作品名和预览,点一下打开大图;点下面的颜色按钮只看这一类。大图里标题下方的小圆点是这幅作品的色板。

## 七、使用自己的域名

1. 在仓库根目录建一个名为 `CNAME` 的文件(没有扩展名),里面只写一行域名,例如 `justinartverse.com`,然后提交并推送。构建脚本会把它放进网站,分享预览图、404 页和 canonical 地址也会自动改用这个域名。
2. GitHub 仓库 Settings → Pages → Custom domain 填同一个域名,点 Save。
3. 在 Cloudflare 的 DNS 里加 4 条 A 记录(`@` → `185.199.108.153`、`185.199.109.153`、`185.199.110.153`、`185.199.111.153`)和 1 条 CNAME(`www` → `justin9189.github.io`),代理状态都选 **DNS only**(灰色云朵)。
4. 等 GitHub 的 DNS 检查通过后,勾选 **Enforce HTTPS**。

## 六、出问题了?

- **Studio 提示令牌失效**:令牌过期或被删了。在解锁页点 **Forgot password or token expired**,用新令牌重新设置。
- **忘记 Studio 密码**:同上,重新设置就行,作品不受影响。
- **网站没更新**:看仓库的 Actions 页面,点开红叉的那次运行,看 `python scripts/build.py` 这一步的报错。
- **本地预览**:`pip install -r requirements.txt && python scripts/build.py`,然后用 `python -m http.server -d _site` 打开 `http://localhost:8000`。

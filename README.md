# 📚 Fast EPUB Translator

将英文 EPUB 书籍翻译成中文 EPUB — **完全离线、完全免费**。

使用 **神经机器翻译 (NMT)** 模型在本地运行，不调用任何付费 API。

## 支持的模型

| 模型 | 大小 | 速度 | 质量 | 说明 |
|------|------|------|------|------|
| **MarianMT** (Helsinki-NLP/opus-mt-en-zh) | ~300 MB | ⚡ 快 | ★★★☆ | 默认推荐，CPU 即可 |
| **NLLB-200** (facebook/nllb-200-distilled-600M) | ~600 MB | 🐢 较慢 | ★★★★ | Meta 出品，质量更高 |

## 快速开始

### 1. 安装依赖

```bash
# 建议使用 Python 3.10+
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

> **注意**：`torch` 默认安装 CPU 版本。如果你有 NVIDIA GPU，可安装 CUDA 版本以大幅加速翻译：
> ```bash
> pip install torch --index-url https://download.pytorch.org/whl/cu121
> ```

### 2. 启动服务

```bash
python app.py
```

服务启动后访问 **http://localhost:8000**

### 3. 使用

1. 打开浏览器访问 `http://localhost:8000`
2. 拖拽或选择一个英文 EPUB 文件
3. 选择翻译模型（MarianMT 快速版 / NLLB 高质量版）
4. 点击"开始翻译"
5. 等待翻译完成后下载中文 EPUB

## 首次运行

首次翻译时会自动从 Hugging Face 下载模型（MarianMT ~300MB / NLLB ~600MB），之后会缓存到本地，后续运行无需重新下载。

## 性能参考

- **CPU (M1 Mac / 8核)**：一本 200 页的书约 10-30 分钟
- **GPU (RTX 3060)**：一本 200 页的书约 2-5 分钟

翻译速度取决于书的文字量和硬件配置。

## 技术栈

- **后端**：FastAPI + Python
- **翻译引擎**：Hugging Face Transformers (MarianMT / NLLB)
- **EPUB 处理**：ebooklib + BeautifulSoup
- **前端**：原生 HTML/JS + Tailwind CSS

## 项目结构

```
fast_epub_translator/
├── app.py                  # FastAPI Web 应用
├── translator.py           # NMT 翻译引擎封装
├── epub_processor.py       # EPUB 解析与重建
├── requirements.txt        # Python 依赖
├── templates/
│   └── index.html          # Web 界面
└── README.md
```

## License

MIT

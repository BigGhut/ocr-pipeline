import gc

import paddle


class OCREngine:
    def __init__(self):
        self.ocr = None

    def __enter__(self):
        from paddleocr import PaddleOCR

        self.ocr = PaddleOCR(lang="ru")
        return self.ocr

    def __exit__(self, *args):
        del self.ocr
        gc.collect()
        paddle.device.cuda.empty_cache()

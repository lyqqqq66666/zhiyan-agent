import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np

# 测试1: 不使用中文字体
plt.figure(figsize=(6, 4))
plt.text(0.5, 0.7, '测试中文显示', fontsize=20, ha='center')
plt.text(0.5, 0.3, 'Test English', fontsize=20, ha='center')
plt.xlim(0, 1)
plt.ylim(0, 1)
plt.title('Without Chinese Font')
plt.axis('off')
plt.savefig('/home/ubuntu/projects/backend/kmeans/export/test_without_font.png', dpi=150, bbox_inches='tight')
plt.close()
print("✓ Generated test_without_font.png")

# 测试2: 使用中文字体
font_path = "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"
chinese_font = font_manager.FontProperties(fname=font_path)

plt.figure(figsize=(6, 4))
plt.text(0.5, 0.7, '测试中文显示', fontsize=20, ha='center', fontproperties=chinese_font)
plt.text(0.5, 0.3, 'Test English', fontsize=20, ha='center', fontproperties=chinese_font)
plt.xlim(0, 1)
plt.ylim(0, 1)
plt.title('With Chinese Font', fontproperties=chinese_font)
plt.axis('off')
plt.savefig('/home/ubuntu/projects/backend/kmeans/export/test_with_font.png', dpi=150, bbox_inches='tight')
plt.close()
print("✓ Generated test_with_font.png")

print("\n请打开这两个文件对比:")
print("1. test_without_font.png - 中文应该显示为方框")
print("2. test_with_font.png - 中文应该正确显示")

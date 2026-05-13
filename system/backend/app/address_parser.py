"""
中文地址解析与泛化模块
支持中国大陆与台湾地址
"""

import re
from typing import Dict, Optional

class AddressParser:
    """解析中文地址为省/市/区/街道/门牌层级结构"""

    CN_PROVINCES = [
        '北京', '天津', '上海', '重庆',
        '河北', '山西', '辽宁', '吉林', '黑龙江',
        '江苏', '浙江', '安徽', '福建', '江西', '山东',
        '河南', '湖北', '湖南', '广东', '海南',
        '四川', '贵州', '云南', '陕西', '甘肃', '青海',
        '台湾', '内蒙古', '广西', '西藏', '宁夏', '新疆'
    ]

    TW_CITIES = [
        '台北市', '新北市', '桃园市', '台中市', '台南市', '高雄市',
        '基隆市', '新竹市', '嘉义市', '新竹县', '苗栗县', '彰化县',
        '南投县', '云林县', '嘉义县', '屏东县', '宜兰县', '花莲县',
        '台东县', '澎湖县', '金门县', '连江县'
    ]

    def parse(self, address: str) -> Dict[str, str]:
        """拆解地址为省/市/区/街道/门牌"""
        result = {"province": "", "city": "", "district": "", "street": "", "detail": ""}

        if not address:
            return result

        remaining = address.strip()

        # Step 1: Match province (Mainland)
        for prov in self.CN_PROVINCES:
            if prov in remaining:
                result["province"] = prov
                remaining = remaining.replace(prov, "", 1)
                break

        # Step 2: Match Taiwan city/county
        if not result["province"]:
            for city in self.TW_CITIES:
                if city in remaining:
                    result["province"] = city[:2] if '市' in city else city
                    result["city"] = city
                    remaining = remaining.replace(city, "", 1)
                    break

        # Step 3: Match city (市/州/盟)
        if not result["city"]:
            city_match = re.search(r'^(.{0,10}?(?:市|州|盟))', remaining)
            if city_match:
                result["city"] = city_match.group(1)
                remaining = remaining[len(result["city"]):]

        # Step 4: Match district (区/县/旗)
        district_match = re.search(r'^(.{0,10}?(?:区|县|旗))', remaining)
        if district_match:
            result["district"] = district_match.group(1)
            remaining = remaining[len(result["district"]):]

        # Step 5: Match street (街道/镇/乡/路/街/巷)
        street_match = re.search(r'^(.{0,15}?(?:街道|镇|乡|路|街|巷))', remaining)
        if street_match:
            result["street"] = street_match.group(1)
            remaining = remaining[len(result["street"]):]

        result["detail"] = remaining.strip()
        return result

    def generalize(self, address: str, level: str = "city") -> str:
        """按层级泛化地址"""
        parsed = self.parse(address)

        if level == "province":
            return parsed["province"] or address[:2]
        elif level == "city":
            parts = [p for p in [parsed["province"], parsed["city"]] if p]
            return "".join(parts) or address[:6]
        elif level == "district":
            parts = [p for p in [parsed["province"], parsed["city"], parsed["district"]] if p]
            return "".join(parts) or address[:10]

        return address

# Simple test
if __name__ == "__main__":
    parser = AddressParser()
    test_cases = [
        "福建省福州市鼓楼区软件大道89号软件园A区1号楼",
        "浙江省杭州市西湖区文三路478号华星时代广场",
        "台湾台北市信义区松高路12号",
        "广东省深圳市南山区科技园"
    ]
    for addr in test_cases:
        print(f"Original: {addr}")
        print(f"Parsed: {parser.parse(addr)}")
        print(f"Generalized(city): {parser.generalize(addr, 'city')}")
        print("-" * 50)

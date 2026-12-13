"""标准化：名称归一、品牌、电话拆分、区县识别。纯函数，不依赖数据库和网络。"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

BEIJING_DISTRICTS = (
    "东城区", "西城区", "朝阳区", "丰台区", "石景山区", "海淀区", "门头沟区", "房山区",
    "通州区", "顺义区", "昌平区", "大兴区", "怀柔区", "平谷区", "密云区", "延庆区",
)

_BRACKETS = re.compile(r"[(\[【〔<《].*?[)\]】〕>》]")
_MOBILE = re.compile(r"^1[3-9]\d{9}$")
_PHONE_SPLIT = re.compile(r"[;；,，/、|]+")
_FREE_MAIL = {
    "qq.com", "foxmail.com", "163.com", "126.com", "yeah.net", "sina.com", "sina.cn",
    "sohu.com", "139.com", "189.cn", "aliyun.com", "gmail.com", "hotmail.com",
    "outlook.com", "live.com", "yahoo.com", "icloud.com",
}


def to_halfwidth(text: str) -> str:
    """全角转半角（NFKC 同时把全角括号、数字、字母转成半角）。"""
    return unicodedata.normalize("NFKC", text or "")


def normalize_name(name: str) -> str:
    s = to_halfwidth(name)
    s = _BRACKETS.sub("", s)
    s = re.sub(r"\s+", "", s)
    return s.lower()


def extract_brand(name: str) -> str | None:
    """取括号前的部分作为品牌，如 如家酒店(国贸店) → 如家酒店。没有括号时返回整个归一名称。"""
    s = re.sub(r"\s+", "", to_halfwidth(name))
    head = re.split(r"[(\[【〔]", s, maxsplit=1)[0]
    return head.lower() or None


@dataclass(frozen=True)
class Phone:
    value: str
    kind: str          # phone 座机 / mobile 手机
    is_personal: bool  # 手机号视为疑似个人信息


def clean_phone(raw: str) -> str:
    """只保留号码本身：去掉"吴老师"之类的姓名称呼、分机号、空格和横线。
    北京本地 7～8 位号码补上区号 010（collector 只采北京）。"""
    s = to_halfwidth(raw)
    s = re.split(r"转|分机|ext|x(?=\d)", s, maxsplit=1, flags=re.I)[0]
    s = re.sub(r"[^\d+]", "", s)
    s = re.sub(r"^\+?86(?=1[3-9]\d{9}$)", "", s)
    s = re.sub(r"^\+?86(?=10\d{8}$)", "0", s)
    if re.fullmatch(r"[2-9]\d{6,7}", s):
        s = "010" + s
    return s


def is_valid_phone(value: str) -> bool:
    """手机号、带区号的座机（区号 3～4 位 + 7～8 位）、400/800 号码。分机号碎片等一律丢弃。"""
    return bool(_MOBILE.match(value) or re.fullmatch(r"0\d{9,11}", value)
                or re.fullmatch(r"[48]00\d{7}", value))


def split_phones(raw: str | None) -> list[Phone]:
    if not raw:
        return []
    result: list[Phone] = []
    seen = set()
    for part in _PHONE_SPLIT.split(to_halfwidth(raw)):
        value = clean_phone(part)
        if not is_valid_phone(value) or value in seen:
            continue
        seen.add(value)
        mobile = bool(_MOBILE.match(value))
        result.append(Phone(value, "mobile" if mobile else "phone", mobile))
    return result


def is_personal_email(email: str) -> bool:
    """免费邮箱视为疑似个人邮箱（第一期从严）。"""
    domain = email.rsplit("@", 1)[-1].lower()
    return domain in _FREE_MAIL


def detect_district(district: str | None, address: str | None = None) -> str | None:
    if district:
        d = district.strip()
        if d in BEIJING_DISTRICTS:
            return d
        for name in BEIJING_DISTRICTS:
            if d and name.startswith(d):
                return name
    if address:
        for name in BEIJING_DISTRICTS:
            if name in address:
                return name
        for name in BEIJING_DISTRICTS:   # 地址里常写"朝阳"而不带"区"
            if name[:-1] in address:
                return name
        if "经济技术开发区" in address or "亦庄" in address:   # 亦庄开发区主体在大兴
            return "大兴区"
    return None

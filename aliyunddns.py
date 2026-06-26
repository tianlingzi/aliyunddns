import re
import ipaddress
from urllib.request import urlopen
from datetime import datetime

from alibabacloud_alidns20150109.client import Client as Alidns20150109Client
from alibabacloud_tea_openapi import models as open_api_models
from alibabacloud_alidns20150109 import models as alidns_20150109_models
from alibabacloud_tea_util import models as util_models

# ==================== 必填配置 ===www.tianlingzi.top=====

access_key_id = ""  # 阿里云AccessKey ID（从阿里云控制台获取）
access_key_secret = ""  # 阿里云AccessKey Secret（从阿里云控制台获取）
domain = "example.com"  # 主域名（如：example.com，不带www）

# ==================== IPv4 解析配置 ===www.tianlingzi.top=====

ipv4_flag = 0  # 是否开启IPv4解析（1=开启，0=关闭）
name1_ipv4 = "*"  # IPv4子域名前缀，多个用逗号分隔（如："*,www,@"）
ipv4_endpoints = [
    'https://4.ident.me',
    'https://ipv4.seeip.org',
    'https://api4.ipy.ch',
    'https://4.tnedi.me',
]
ipv4_repetition = 2  # IPv4获取失败后重试次数（0=不重试）

# ==================== IPv6 解析配置 ===www.tianlingzi.top=====

ipv6_flag = 1  # 是否开启IPv6解析（1=开启，0=关闭）
name1_ipv6 = "*"  # IPv6子域名前缀，多个用逗号分隔（如："*,www,@"）
ipv6_endpoints = [
    'https://6.ident.me',
    'https://ipv6.seeip.org',
    'https://api6.ipy.ch',
    'https://6.tnedi.me',
]
ipv6_repetition = 2  # IPv6获取失败后重试次数（0=不重试）


def log(msg):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {msg}")


def create_client() -> Alidns20150109Client:
    config = open_api_models.Config(
        access_key_id=access_key_id,
        access_key_secret=access_key_secret
    )
    config.endpoint = 'alidns.aliyuncs.com'
    return Alidns20150109Client(config)


def get_public_ip(endpoints, version='ipv4', timeout=10, retries=0):
    attempts = retries + 1 if retries >= 0 else 1
    for attempt in range(attempts):
        got = None
        for idx, url in enumerate(endpoints, start=1):
            try:
                data = urlopen(url, timeout=timeout).read()
                if isinstance(data, bytes):
                    text = data.decode('utf-8', errors='ignore').strip()
                else:
                    text = str(data).strip()
            except Exception:
                text = None
            if version == 'ipv4':
                if text:
                    ipv4_pattern = r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b"
                    ipv4_addresses = re.findall(ipv4_pattern, text)
                    if ipv4_addresses:
                        candidate = ipv4_addresses[-1]
                    else:
                        candidate = None
                    if candidate:
                        parts = candidate.split('.')
                        if len(parts) == 4 and all(p.isdigit() and 0 <= int(p) <= 255 for p in parts):
                            try:
                                ip_obj = ipaddress.IPv4Address(candidate)
                                if not ip_obj.is_private and not ip_obj.is_loopback and not ip_obj.is_link_local:
                                    got = candidate
                                    break
                            except ipaddress.AddressValueError:
                                pass
                if idx < len(endpoints):
                    log(f"获取ipv4失败，使用接口{idx+1}(备用)。")
            else:
                if text:
                    try:
                        ip_obj = ipaddress.IPv6Address(text)
                        if not ip_obj.is_private and not ip_obj.is_loopback and not ip_obj.is_link_local:
                            got = text
                            break
                    except ipaddress.AddressValueError:
                        pass
                if idx < len(endpoints):
                    log(f"获取ipv6失败，使用接口{idx+1}(备用)。")
        if got:
            return got
        else:
            log(f"接口1-{len(endpoints)}均获取{version}失败,第{attempt+1}次重试。")
    return None


def update_domain_record(client, record_id, rr, record_type, value):
    request = alidns_20150109_models.UpdateDomainRecordRequest(
        record_id=record_id,
        rr=rr,
        type=record_type,
        value=value
    )
    runtime_options = util_models.RuntimeOptions(
        connect_timeout=10000,
        read_timeout=10000
    )
    client.update_domain_record_with_options(request, runtime_options)


def add_domain_record(client, domain_name, rr, record_type, value):
    request = alidns_20150109_models.AddDomainRecordRequest(
        domain_name=domain_name,
        rr=rr,
        type=record_type,
        value=value
    )
    runtime_options = util_models.RuntimeOptions(
        connect_timeout=10000,
        read_timeout=10000
    )
    client.add_domain_record_with_options(request, runtime_options)


def describe_sub_domain_records(client, domain_name, sub_domain, record_type):
    request = alidns_20150109_models.DescribeSubDomainRecordsRequest(
        domain_name=domain_name,
        sub_domain=sub_domain,
        type=record_type
    )
    runtime_options = util_models.RuntimeOptions(
        connect_timeout=10000,
        read_timeout=10000
    )
    response = client.describe_sub_domain_records_with_options(request, runtime_options)
    return response.body


def delete_sub_domain_records(client, domain_name, rr, record_type):
    request = alidns_20150109_models.DeleteSubDomainRecordsRequest(
        domain_name=domain_name,
        rr=rr,
        type=record_type
    )
    runtime_options = util_models.RuntimeOptions(
        connect_timeout=10000,
        read_timeout=10000
    )
    client.delete_sub_domain_records_with_options(request, runtime_options)


def update_dns_records(client, domain_name, names, ip, record_type, version):
    for name in names:
        log(f"正在解析域名：{name}.{domain_name}")
        sub_domain = f"{name}.{domain_name}"
        try:
            response = describe_sub_domain_records(client, domain_name, sub_domain, record_type)
            total_count = response.total_count
            records = response.domain_records.record if response.domain_records else []
        except Exception as e:
            log(f"获取域名解析记录列表失败：{e}")
            continue

        if total_count == 0:
            try:
                add_domain_record(client, domain_name, name, record_type, ip)
                log("新建域名解析成功")
            except Exception as e:
                log(f"新建域名解析失败：{e}")
        elif total_count == 1:
            if records[0].value.strip() != ip.strip():
                record_id = records[0].record_id
                try:
                    update_domain_record(client, record_id, name, record_type, ip)
                    log("修改域名解析成功")
                except Exception as e:
                    log(f"修改域名解析失败：{e}")
            else:
                log(f"{version}地址没变")
        elif total_count > 1:
            try:
                delete_sub_domain_records(client, domain_name, name, record_type)
                add_domain_record(client, domain_name, name, record_type, ip)
                log("修改域名解析成功")
            except Exception as e:
                log(f"删除并重建解析记录失败：{e}")


def main():
    if not access_key_id or not access_key_secret:
        log("错误：access_key_id 或 access_key_secret 为空，请填写正确的凭证")
        return

    log(f"开始解析主域名：{domain}")

    try:
        client = create_client()
    except Exception as e:
        log(f"创建阿里云客户端失败：{e}")
        return

    log("\n进行ipv4解析")
    if ipv4_flag == 1:
        ipv4 = get_public_ip(ipv4_endpoints, version='ipv4', timeout=10, retries=ipv4_repetition)
        if ipv4 is None:
            log("获取ipv4失败，停止ipv4解析")
        else:
            log(f"获取ipv4成功：{ipv4}")
            names = name1_ipv4.split(",")
            update_dns_records(client, domain, names, ipv4, "A", "IPv4")

    log("\n进行ipv6解析")
    if ipv6_flag == 1:
        ipv6 = get_public_ip(ipv6_endpoints, version='ipv6', timeout=10, retries=ipv6_repetition)
        if ipv6 is None:
            log("获取ipv6失败，停止ipv6解析")
        else:
            log(f"获取ipv6成功：{ipv6}")
            names = name1_ipv6.split(",")
            update_dns_records(client, domain, names, ipv6, "AAAA", "IPv6")

    log("\n完成")


if __name__ == '__main__':
    main()
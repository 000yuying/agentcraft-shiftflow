"""受信任 proxy 與訪客 IP；Cloudflare Tunnel 後面才需要設定 TRUSTED_PROXIES。"""
import ipaddress
import os


def trusted_proxies(value=None):
    """解析逗號分隔的 IP／CIDR；未設定為空（不信任任何 proxy），無效值或 * 拋出 ValueError。"""
    raw = os.environ.get('TRUSTED_PROXIES', '') if value is None else value
    networks = []
    for item in (part.strip() for part in raw.split(',')):
        if not item:
            continue
        if item == '*':
            raise ValueError('TRUSTED_PROXIES 不接受 *，請列出 cloudflared 的 IP 或子網段。')
        try:
            networks.append(ipaddress.ip_network(item, strict=False))
        except ValueError:
            raise ValueError(f'TRUSTED_PROXIES 含無效值：{item}') from None
    return tuple(networks)


def _trusted(address, networks):
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    return any(ip in network for network in networks)


def client_ip(request, networks=None):
    """直接連線者受信任時，從 X-Forwarded-For 由右往左取第一個不受信任的位址；偽造左側無效。"""
    networks = trusted_proxies() if networks is None else networks
    peer = request.client.host if request.client else ''
    if not networks or not _trusted(peer, networks):
        return peer
    hops = [hop.strip() for header in request.headers.getlist('x-forwarded-for') for hop in header.split(',') if hop.strip()]
    for hop in reversed(hops):
        if not _trusted(hop, networks):
            return hop
    return hops[0] if hops else peer

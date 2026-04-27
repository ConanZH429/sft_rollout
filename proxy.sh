#!/bin/bash

# ===== 默认参数 =====
default_proxy_host="proxyhk.huawei.com"
# default_proxy_host="10.195.176.39"
default_proxy_port="8080"
default_username=""

# ===== 公共代理 =====
yellow_public_proxy="10.90.54.64"
green_public_proxy="90.91.56.202"
public_proxy_port="3128"


# ===== 工具函数 =====
info() { echo -e "\033[1;32mINFO:\033[0m $*"; }
warn() { echo -e "\033[1;33mWARN:\033[0m $*"; }
error() { echo -e "\033[1;31mERROR:\033[0m $*" >&2; exit 1; }

urlencode() {
    local string="$1"
    local encoded=""
    local pos c o

    # 将字符串转换为字符数组进行处理
    for (( pos=0; pos<${#string}; pos++ )); do
        c="${string:$pos:1}"
        case "$c" in
            # 保留字符，不编码
            [-_.~a-zA-Z0-9] ) o="${c}" ;;
            # 需要编码的字符
            * ) printf -v o '%%%02X' "'$c" ;;
        esac
        encoded+="$o"
    done
    echo "$encoded"
}

# 新增：清理IP地址，去掉子网掩码（如 127.0.0.1/8 → 127.0.0.1，::1/128 → ::1）
clean_ip() {
    local ip="$1"
    # 去掉 / 及后面的所有字符（子网掩码）
    echo "${ip%%/*}"
}

# ===== 测试公共代理的连通性 =====
check_public_proxy() {
    # 测试黄区公共代理
    if ping -c 1 -W 1 "$yellow_public_proxy" &> /dev/null; then
        echo "$yellow_public_proxy"  # 返回可用的代理IP
        return 0
    fi
    
    # 测试绿区公共代理
    if ping -c 1 -W 1 "$green_public_proxy" &> /dev/null; then
        echo "$green_public_proxy"  # 返回可用的代理IP
        return 0
    fi
    
    return 1  # 没有可用的代理
}



# ===== 设置代理函数 =====
set_proxy() {
    # 检查公共代理可用性
    local proxy_public=$(check_public_proxy)
    local proxy_host proxy_port local_ips no_proxy_list ip
    local proxy_user proxy_pass proxy_pass_encode proxy_url 
    local choice use_public_proxy

    if [[ -n "$proxy_public" ]]; then
        read -p "检测到可用的公共代理 [$proxy_public]，是否直接使用？[y/N] " use_public_proxy
        if [[ "$use_public_proxy" =~ [yY] ]]; then
            # 设置公共代理
            proxy_host="$proxy_public"
            proxy_port="$public_proxy_port"
		proxy_user=""
		proxy_pass=""
        fi
    else
        warn "未检测到可用的公共代理，请继续设置个人代理。"
    fi

    # 设置个人代理
if [[ ! "$use_public_proxy" =~ [yY] ]]; then
	# 提示用户输入代理信息
	read -p "请输入代理地址（默认：${default_proxy_host}）: " proxy_host
	proxy_host=${proxy_host:-${default_proxy_host}}
	read -p "请输入代理端口（默认：${default_proxy_port}）: " proxy_port
	proxy_port=${proxy_port:-${default_proxy_port}}
	read -p "请输入代理用户名（默认：${default_username}）: " proxy_user
	proxy_user=${proxy_user:-${default_username}}
	if [[ -n "$proxy_user" ]]; then
		# 使用-s选项使密码输入不显示
		info "当前用户名：${proxy_user}"
		read -s -p "请输入代理密码: " proxy_pass
		echo
	fi
fi

    
    # 构造代理URL（带或不带认证信息）
    if [[ -n "$proxy_user" && -n "$proxy_pass" ]]; then
        proxy_pass_encode=$(urlencode "$proxy_pass")
        proxy_url="http://${proxy_user}:${proxy_pass_encode}@${proxy_host}:${proxy_port}"
    else
        proxy_url="http://${proxy_host}:${proxy_port}"
    fi

    # 获取本地网卡IP（只保留IPv4和纯IPv6地址）
    local_ips=$(ip -o addr show | awk '{print $4}' | grep -v "link/ether")
    # 初始化no_proxy列表（基础豁免地址）
    no_proxy_list="localhost,127.0.0.1,::1,${proxy_host}"
    
    # 遍历本地IP，清理后加入no_proxy
    for ip in $local_ips; do
        cleaned_ip=$(clean_ip "$ip")
        # 过滤空值和重复IP，避免no_proxy冗余
        if [[ -n "$cleaned_ip" && ! "$no_proxy_list" =~ "$cleaned_ip" ]]; then
            no_proxy_list="${no_proxy_list},${cleaned_ip}"
        fi
    done

    # 设置环境变量
    export http_proxy="$proxy_url"
    export https_proxy="$proxy_url"
    export ftp_proxy="$proxy_url"
    export no_proxy="$no_proxy_list"

    # 测试连接
    if command -v curl &> /dev/null; then
        info "正在测试代理对国内网站的连通性..."
        if curl --max-time 5 -Lks www.baidu.com | grep -q "百度一下，你就知道"; then
            info "✅ 连接baidu成功，代理配置有效！"
        elif curl --max-time 5 -Lks www.baidu.com | grep -q "您的设备/账号没有访问外网权限"; then
            warn "您的设备/账号没有访问外网权限，请检查代理用户、密码是否配置正确。"
            warn "检查命令: env | grep proxy"
            warn "检查命令会打印之前输入（包含密码），请注意相关风险"
        else
            warn "⚠️ 代理配置测试失败，请检查代理地址、端口、用户、密码是否正确配置"
            warn "检查命令: env | grep proxy"
            warn "检查命令会打印之前输入（包含密码），请注意相关风险"
        fi

        info "正在测试代理对国外网站的连通性..."
        if curl --max-time 5 -Lks github.com | grep -q "github"; then
            info "✅ 连接github成功，代理配置有效！"
        elif curl --max-time 5 -Lks github.com | grep -q "您的设备/账号没有访问外网权限"; then
            warn "您的设备/账号没有访问外网权限，请检查代理用户、密码是否配置正确。"
            warn "检查命令: env | grep proxy"
            warn "检查命令会打印之前输入（包含密码），请注意相关风险"
        else
            warn "⚠️ 代理配置测试失败，请检查代理地址、端口、用户、密码是否正确配置"
            warn "检查命令: env | grep proxy"
            warn "检查命令会打印之前输入（包含密码），请注意相关风险"
        fi
        
    else
        warn "⚠️ 注意：未安装 curl，跳过代理连接测试"
    fi

    # 可选：写入 ~/.bashrc 或 ~/.bash_profile 持久化
    info "是否写入 ~/.bashrc 以使配置永久生效？"
    warn "⚠️ 注意：写入文件会将您的账号密码会明文保存在系统，请注意相关风险。"
    warn "默认不写入，只在当前Shell生效。直接回车即可"
    info "请输入您的选择 [y/N] "
    read -p "" choice
    if [[ "$choice" =~ [yY] ]]; then
        echo "export http_proxy=\"$http_proxy\"" >> ~/.bashrc
        echo "export https_proxy=\"$http_proxy\"" >> ~/.bashrc
        echo "export ftp_proxy=\"$http_proxy\"" >> ~/.bashrc
        echo "export no_proxy=\"$no_proxy_list\"" >> ~/.bashrc
        source ~/.bashrc
        info "配置已写入 ~/.bashrc，如果代理未生效，请运行 'source ~/.bashrc' 。"
    else
        info "代理设置只在当前Shell会话中有效。"
    fi
}


# ===== 清除代理函数 =====
clear_proxy() {
    unset HTTP_PROXY
    unset HTTPS_PROXY
    unset NO_PROXY
    unset ftp_proxy
    unset http_proxy
    unset https_proxy
    unset no_proxy
    echo "代理设置已清除"

    # 从.bashrc中删除代理设置
    cp ~/.bashrc ~/.bashrc.proxy.bak
    sed -i '/^export HTTP_PROXY=/d' ~/.bashrc
    sed -i '/^export HTTPS_PROXY=/d' ~/.bashrc
    sed -i '/^export NO_PROXY=/d' ~/.bashrc
    sed -i '/^export http_proxy=/d' ~/.bashrc
    sed -i '/^export https_proxy=/d' ~/.bashrc
    sed -i '/^export no_proxy=/d' ~/.bashrc
    echo "已清除~/.bashrc中代理，原文件保存为~/.bashrc.proxy.bak"
    
    # 从/etc/profile中删除代理设置
    cp /etc/profile /etc/profile.proxy.bak
    sed -i '/^export HTTP_PROXY=/d' /etc/profile
    sed -i '/^export HTTPS_PROXY=/d' /etc/profile
    sed -i '/^export NO_PROXY=/d' /etc/profile
    sed -i '/^export http_proxy=/d' /etc/profile
    sed -i '/^export https_proxy=/d' /etc/profile
    sed -i '/^export no_proxy=/d' /etc/profile
    echo "已清除/etc/profile中代理，原文件保存为/etc/profile.proxy.bak"
}


# ===== 脚本启动 =====
info "如果需要设置默认代理地址、端口、用户名(多次使用脚本时，避免重复输入)"
info "可修改脚本开头默认参数"

SCRIPT_NAME=$(basename "${BASH_SOURCE[0]}")
info "正确设置代理方式：source $SCRIPT_NAME"
info "清除代理的方式：source $SCRIPT_NAME -c"
echo ""

# 检查是否有清除代理的参数
if [[ "$1" == "--clear" || "$1" == "-c" ]]; then
    clear_proxy
else
    set_proxy
fi

# ===== 清理脚本参数 =====
default_proxy_host=""
default_proxy_port=""
default_username=""

yellow_public_proxy=""
green_public_proxy=""
public_proxy_port=""

SCRIPT_NAME=""

from typing import Dict, Type
import functools

# 全局映射表（单例，所有导入处共享同一个字典）
_FILTER_MAP: Dict[str, Type] = {}

def register_filter(filter_name: str = "") -> Type:
    """
    类注册器装饰器：且保留原对象元信息
    :param filter_name: 注册名称，为空则自动提取类名
    :return: 装饰器函数
    """
    def decorator(item: Type) -> Type:
        # 复制类的元信息到新类（这里直接复用原类，仅更新元信息）
        wrapped_item = item
        functools.update_wrapper(
            wrapper=wrapped_item,  # 要更新的对象（原类）
            wrapped=item,          # 原始对象（和wrapper是同一个，仅规范传参）
            assigned=('__name__', '__doc__', '__module__', '__annotations__'),  # 保留的元信息
            updated=()             # 不更新__dict__中的字段
        )
        
        # 确定最终注册名称
        final_name = filter_name if filter_name else item.__name__
        
        # 校验重复注册
        if final_name in _FILTER_MAP:
            raise ValueError(f"filter名称 '{final_name}' 已被注册，不可重复注册")
        
        # 注册（注意：注册的是原item，而非包装后的，不影响使用）
        _FILTER_MAP[final_name] = item
        
        # 返回包装后的对象（保留元信息）
        return wrapped_item
    
    return decorator

def get_filter(filter_name: str) -> Type:
    """
    获取已注册的filter函数（全局共享）
    :param filter_name: 注册名
    :return: 异步filter类
    :raises KeyError: 名称不存在时抛出
    """
    if filter_name not in _FILTER_MAP:
        raise KeyError(f"Registered filter not found: {filter_name}, registered list: {list(_FILTER_MAP.keys())}")
    return _FILTER_MAP[filter_name]

def list_filters() -> Dict[str, Type]:
    """返回所有已注册的filter映射表（只读视图，避免外部修改）"""
    return dict(_FILTER_MAP)  # 返回副本，防止外部直接修改原字典
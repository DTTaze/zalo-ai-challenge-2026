"""Tool contracts shared by execution, guided decoding, and prompt documentation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from src.data.data_store import BusinessStore
from src.domain.tools.calculations import aggregate_tool, balance_tool, compare_tool, convert_units_tool, ratio_tool
from src.domain.tools.debt import debt_flow_tool
from src.domain.tools.discovery import catalog_tool, column_mapping_tool
from src.domain.tools.inspection import lookup_tool, resolve_entity_tool, values_tool
from src.domain.tools.ranking import rank_tool
from src.domain.tools.revenue import revenue_clean_tool
from src.domain.tools.temporal import lot_inventory_as_of_tool, phone_debt_as_of_tool, resolve_period_tool


ToolHandler = Callable[[BusinessStore, dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, str | tuple[str, ...]]
    required: tuple[str, ...]
    handler: ToolHandler
    example: str = ""

    @property
    def args_schema(self) -> dict[str, Any]:
        """A permissive JSON schema; handlers still validate conditional rules."""
        return {
            "type": "object",
            "properties": {name: {"type": list(kind) if isinstance(kind, tuple) else kind}
                           for name, kind in self.parameters.items()},
            "required": list(self.required),
            "additionalProperties": True,
        }


def _spec(
    name: str, description: str, parameters: dict[str, str | tuple[str, ...]],
    required: tuple[str, ...] = (), handler: ToolHandler | None = None, example: str = "",
) -> ToolSpec:
    if handler is None:
        raise ValueError(f"Tool {name!r} must have a registered handler")
    return ToolSpec(name, description, parameters, required, handler, example)


_SPECS = (
    _spec("catalog", "Liệt kê bảng, cột, alias, cột rỗng, profile và quan hệ ứng viên. Xem key_family, match_rate và right_repeated_keys trước khi join; lookup_not_unique không an toàn cho join nhiều-một. Quan hệ ứng viên chưa chứng minh ý nghĩa nghiệp vụ.",
          {"tables": ("array", "string")}, handler=catalog_tool,
          example='{"tables":["..."]} (bỏ tables để xem toàn bộ)'),
    _spec("column_mapping", "Tra header/vị trí cột nguồn, phép parse tiền/số lượng và trạng thái xác minh.",
          {"table": "string"}, ("table",), column_mapping_tool, '{"table":"..."}'),
    _spec("aggregate", "Tổng hợp số, đếm, trung bình, bình quân gia quyền hoặc nhóm; hỗ trợ filter, period, join (khóa đơn hoặc 1–3 cột song song), prep và variants.",
          {"tables": "array", "metric": "object", "filters": "array", "period": "object", "group_by": "array",
           "having": "object", "group_result": "string", "variant_output": "string",
           "join": ("object", "array"), "prep": "object", "variants": "array", "shift": ("object", "string"),
           "sort": "string", "limit": "integer"},
          ("tables", "metric"), aggregate_tool, example='{"tables":["..."],"prep":{"ffill_group_by":"mã_đơn","ffill":["ngày","trạng_thái"],"dedupe_exact":true},"join":{"table":"...","left_on":"...","right_on":"...","columns":["..."]},"filters":[{"column":"...","op":"eq|neq|in|contains|not_contains|gt|gte|lt|lte|is_null|not_null","value":"..."}],"period":{"column":"...","from":"YYYY-MM-DD","to":"YYYY-MM-DD"},"metric":{"op":"sum|count_rows|count_distinct|avg|weighted_avg|min|max|sum_product|sum_difference","column":"...","columns":["đơn_giá","số_lượng"],"number_kind":"money|qty|plain"},"group_by":["..."],"having":{"op":"gte","value":4},"group_result":"count|rows","sort":"desc","limit":10}'),
    _spec("compare", "So sánh hai biến thể của cùng metric; mode difference hoặc percent_change.",
          {"tables": "array", "metric": "object", "variants": "array", "mode": "string", "filters": "array", "period": "object"},
          ("tables", "metric", "variants"), compare_tool, example='{"tables":["..."],"metric":{"op":"sum","column":"..."},"variants":[{"period":{...}},{"period":{...}}],"mode":"difference|percent_change"}'),
    _spec("ratio", "Tính tỷ lệ phần trăm giữa hai biến thể của cùng metric.",
          {"tables": "array", "metric": "object", "variants": "array", "filters": "array", "period": "object"},
          ("tables", "metric", "variants"), ratio_tool, example='{"tables":["..."],"metric":{"op":"sum","column":"..."},"variants":[{"period":{...}},{"period":{...}}]}'),
    _spec("values", "Đếm tần suất các giá trị trong một cột sau lọc.",
          {"tables": "array", "column": "string", "filters": "array", "limit": "integer"}, ("tables", "column"), values_tool,
          example='{"tables":["..."],"column":"..."}'),
    _spec("lookup", "Xem vài dòng của các cột đã chọn sau lọc; join có thể dùng left_on/right_on là danh sách khóa cùng thứ tự.",
          {"tables": "array", "columns": "array", "filters": "array", "limit": "integer"}, ("tables", "columns"), lookup_tool,
          example='{"tables":["..."],"columns":["..."]}'),
    _spec("resolve_entity", "Tìm ứng viên thực thể theo tên gần đúng trong cột đã chọn.",
          {"tables": "array", "column": "string", "query": "string", "filters": "array", "limit": "integer"},
          ("tables", "column", "query"), resolve_entity_tool,
          example='{"tables":["..."],"column":"...","query":"..."}'),
    _spec("resolve_period", "Giải ngày tương đối thành khoảng ngày theo as_of_date.",
          {"kind": "string", "as_of_date": "string", "from": "string", "to": "string",
           "n": "integer", "month": "integer", "quarter": "integer", "year": "integer"},
          handler=resolve_period_tool,
          example='{"kind":"today|yesterday|this_week|last_week|this_month|previous_month|ytd","as_of_date":"YYYY-MM-DD"}'),
    _spec("convert_units", "Quy đổi số lượng theo hệ số trên dòng, quy tắc README hoặc unit_conversion trỏ tới bảng sản phẩm + đơn vị; chỉ cộng khi mọi dòng cùng đơn vị cơ bản, báo thiếu hay mâu thuẫn quy tắc.",
          {"tables": "array", "quantity_column": "string", "factor_column": "string",
           "product_column": "string", "unit_column": "string", "unit_conversion": "object",
           "filters": "array", "period": "object", "round_decimals": "integer"},
          ("tables", "quantity_column"), convert_units_tool,
          example='{"tables":["..."],"quantity_column":"...","product_column":"...","unit_column":"..."}'),
    _spec("balance", "Cộng/trừ 2–5 truy vấn metric có dấu để tính số dư.",
          {"terms": "array", "round_decimals": "integer"}, ("terms",), balance_tool,
          example='{"terms":[{"sign":1,"query":{"tables":["..."],"metric":{...}}},{"sign":-1,"query":{"tables":["..."],"metric":{...}}}]}'),
    _spec("rank", "Xếp hạng metric trên các dòng đã chọn và gom biến thể tên theo entity_type; topping_split tách món và topping ghi chung ô khi README xác nhận; câu hỏi doanh thu theo rulebook dùng revenue_clean mode=rank để loại cả đơn huỷ/trả.",
          {"tables": "array", "entity_col": "string", "code_col": "string", "entity_type": "string",
           "metric": "object", "k": "integer", "sort": "string", "filters": "array", "period": "object",
           "prep": "object", "join": ("object", "array"), "shift": ("object", "string"),
           "topping_split": "object",
           "output_format": "string", "table_columns": "array"},
          ("tables", "entity_col", "metric"), rank_tool, example='{"tables":["..."],"entity_col":"...","code_col":"...","entity_type":"customer|item|staff|general","metric":{"op":"sum|count_distinct|count_rows","column":"..."},"k":5,"sort":"desc","output_format":"list|table"}'),
    _spec("debt_flow", "Tính công nợ phát sinh, thu nợ, dư nợ và top khách nợ theo đơn/thanh toán.",
          {"order_table": "string", "payment_table": "string", "order_id_col": "string",
           "payment_order_id_col": "string", "order_total_col": "string", "payment_amount_col": "string",
           "order_date_col": "string", "payment_date_col": "string", "payment_method_col": "string",
           "status_col": "string", "channel_col": "string", "customer_col": "string",
           "customer_code_col": "string", "customer_name_col": "string", "customer_lookup": "object",
           "customer_filter": "string", "debt_method_values": "array", "period": "object",
           "cutoff_date": "string", "as_of_date": "string", "round_decimals": "integer",
           "mode": "string", "k": "integer", "output_format": "string", "table_columns": "array"},
          ("order_table", "payment_table", "order_id_col", "payment_order_id_col",
           "order_total_col", "payment_amount_col", "order_date_col", "payment_date_col"),
          debt_flow_tool, example='{"order_table":"...","payment_table":"...","order_id_col":"...","payment_order_id_col":"...","order_date_col":"...","payment_date_col":"...","order_total_col":"...","payment_amount_col":"...","customer_col":"...","period":{"kind":"this_month","as_of_date":"YYYY-MM-DD"},"mode":"debt_added"}'),
    _spec("lot_inventory_as_of", "Tồn lô tại ngày hỏi từ bảng đã chuẩn hóa hoặc mapping bảng lô và chuyển động tường minh; báo dữ liệu sự kiện thiếu.",
          {"as_of_date": "string", "expiry_days": "integer", "sku": "string",
           "lots_table": "string", "movements_table": "string", "lot_id_col": "string",
           "received_date_col": "string", "received_quantity_col": "string",
           "movement_lot_id_col": "string", "sale_date_col": "string", "sold_quantity_col": "string",
           "return_quantity_col": "string", "return_date_col": "string", "status_col": "string",
           "receipt_date_lookup": "object", "sale_date_lookup": "object", "return_date_lookup": "object",
           "status_lookup": "object", "sku_col": "string", "expiry_date_col": "string", "unit_cost_col": "string"},
          ("as_of_date",), lot_inventory_as_of_tool,
          example='{"as_of_date":"YYYY-MM-DD","lots_table":"...","movements_table":"...","lot_id_col":"...","received_date_col":"...","received_quantity_col":"...","movement_lot_id_col":"...","sale_date_col":"...","sold_quantity_col":"...","return_quantity_col":"...","return_date_col":"..."}'),
    _spec("phone_debt_as_of", "Dư nợ điện thoại và các kỳ góp quá hạn tại ngày hỏi; bundle chung nhận mapping sổ hợp đồng/khoản trả. Dùng initial_debt_col hoặc total_col + down_payment_col; lịch góp cần số kỳ, tiền mỗi kỳ và ngày hạn góp.",
          {"as_of_date": "string", "order_id": "string", "contracts_table": "string", "payments_table": "string",
           "order_id_col": "string", "payment_order_id_col": "string", "purchase_date_col": "string",
           "initial_debt_col": "string", "total_col": "string", "down_payment_col": "string",
           "payment_date_col": "string", "payment_amount_col": "string", "ffill_order_id": "boolean",
           "installment_count_col": "string", "installment_amount_col": "string", "due_day_col": "string"},
          ("as_of_date",), phone_debt_as_of_tool,
          example='{"as_of_date":"YYYY-MM-DD","contracts_table":"...","order_id_col":"...","purchase_date_col":"...","initial_debt_col":"...","payment_date_col":"...","payment_amount_col":"...","installment_count_col":"...","installment_amount_col":"...","due_day_col":"..."}'),
    _spec("revenue_clean", "Doanh thu, đơn hợp lệ, xếp hạng tiền hoặc số lượng cơ bản trên đơn hợp lệ, tỷ lệ hủy và so sánh sau khử trùng/loại trả hủy; rank có thể dùng topping_split cho món ghép và metric.unit_conversion cho số lượng thô; trả unanswerable nếu trạng thái hoặc hệ số cần dùng chưa rõ.",
          {"tables": "array", "order_id_col": "string", "date_col": "string", "amount_col": "string",
           "status_col": "string", "return_table": "string", "return_order_id_col": "string",
           "filters": "array", "period": "object",
           "shift": ("object", "string"), "threshold": "number", "variants": "array", "mode": "string",
           "metric_mode": "string", "compare_mode": "string", "dedupe_exact": "boolean",
           "round_decimals": "integer", "prep": "object", "output_format": "string", "customer_col": "string",
           "entity_col": "string", "code_col": "string", "entity_type": "string", "metric": "object",
           "topping_split": "object",
           "k": "integer", "sort": "string", "table_columns": "array"},
          ("tables",), revenue_clean_tool, example='{"tables":["..."],"order_id_col":"...","date_col":"...","amount_col":"...","status_col":"...","return_table":"...","return_order_id_col":"...","filters":[...],"period":{...},"mode":"revenue|rank|order_count|avg_order_value|cancel_rate|compare_percent|compare_diff|peak_day|lowest_day|count_days_gte|list","entity_col":"...","entity_type":"customer|item|staff","metric":{"op":"sum","column":"Số lượng lẻ","number_kind":"qty"}}'),
)


TOOL_REGISTRY: dict[str, ToolSpec] = {spec.name: spec for spec in _SPECS}
assert len(TOOL_REGISTRY) == len(_SPECS), "Duplicate tool name in registry"


def tool_names() -> list[str]:
    return list(TOOL_REGISTRY)

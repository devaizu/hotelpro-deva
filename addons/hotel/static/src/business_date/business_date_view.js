/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
const { Component, onWillStart, useState } = owl;

const FORMAT = { day: "2-digit", month: "short", year: "numeric" };

function formatId(dateStr) {
    if (!dateStr) return "";
    const [y, m, d] = dateStr.split("-").map(Number);
    return new Date(y, m - 1, d).toLocaleDateString("id-ID", FORMAT);
}

export class BusinessDate extends Component {
    setup() {
        this.orm = useService("orm");
        this.companyService = useService("company");
        this.state = useState({ today: "", audit: "" });
        onWillStart(async () => {
            this.state.today = formatId(
                new Date().toISOString().slice(0, 10));
            try {
                const company = this.companyService.currentCompany;
                const rows = await this.orm.searchRead(
                    "res.company", [["id", "=", company.id]],
                    ["hotel_audit_date"]);
                this.state.audit = formatId(
                    rows[0] && rows[0].hotel_audit_date);
            } catch (_e) {
                this.state.audit = "";
            }
        });
    }

    get label() {
        return this.state.audit
            ? `Audit terakhir: ${this.state.audit}`
            : "Belum ada night audit";
    }
}

BusinessDate.template = "hotel.BusinessDate";

registry.category("systray").add(
    "hotel.business_date", { Component: BusinessDate }, { sequence: 1 });

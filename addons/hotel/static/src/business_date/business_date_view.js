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
        this.state = useState({ business: "", audit: "" });
        onWillStart(async () => {
            try {
                const company = this.companyService.currentCompany;
                const rows = await this.orm.searchRead(
                    "res.company", [["id", "=", company.id]],
                    ["hotel_audit_date"]);
                const audit = rows[0] && rows[0].hotel_audit_date;
                this.state.audit = formatId(audit);
                // Hari bisnis aktif = audit terakhir + 1 hari.
                // Sebelum ada audit: hari kalender hari ini.
                if (audit) {
                    const next = new Date(audit + "T00:00:00");
                    next.setDate(next.getDate() + 1);
                    this.state.business = formatId(
                        next.toISOString().slice(0, 10));
                } else {
                    this.state.business = formatId(
                        new Date().toISOString().slice(0, 10));
                }
            } catch (_e) {
                this.state.business = formatId(
                    new Date().toISOString().slice(0, 10));
                this.state.audit = "";
            }
        });
    }

    get label() {
        return this.state.audit
            ? `Audit terakhir: ${this.state.audit} - hari bisnis aktif hari ini`
            : "Belum ada night audit - hari bisnis mengikuti hari kalender";
    }
}

BusinessDate.template = "hotel.BusinessDate";

registry.category("systray").add(
    "hotel.business_date", { Component: BusinessDate }, { sequence: 1 });

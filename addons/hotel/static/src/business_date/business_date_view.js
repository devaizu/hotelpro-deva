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
                const result = await this.orm.call(
                    "res.company", "hotel_business_date", [company.id]);
                this.state.business = formatId(result);
            } catch (_e) {
                this.state.business = "";
            }
        });
    }
}

BusinessDate.template = "hotel.BusinessDate";

registry.category("systray").add(
    "hotel.business_date", { Component: BusinessDate }, { sequence: 1 });

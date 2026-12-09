/** @odoo-module **/

import { Component, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

/**
 * Detail Availability: sisa stok per tipe kamar per tanggal.
 * Data dari model `hotel.room.type.get_detail_availability`;
 * kolom dinamis mengikuti tipe kamar yang terdaftar.
 */
export class HotelDetailAvailability extends Component {
    setup() {
        this.orm = useService("orm");
        this.state = useState({
            loading: true,
            startOffset: 0,
            dates: [],
            types: [],
            rows: [],
        });
        this.load();
    }

    async load() {
        this.state.loading = true;
        const start = new Date();
        start.setHours(12, 0, 0, 0);
        start.setDate(start.getDate() + this.state.startOffset);
        const startIso = `${start.getFullYear()}-${String(start.getMonth() + 1).padStart(2, "0")}-${String(start.getDate()).padStart(2, "0")}`;
        const data = await this.orm.call(
            "hotel.room.type", "get_detail_availability", [],
            { start_date: startIso });
        this.state.dates = data.dates;
        this.state.types = data.types;
        this.state.rows = data.rows;
        this.state.loading = false;
    }

    async prevWeek() {
        this.state.startOffset -= 7;
        await this.load();
    }

    async nextWeek() {
        this.state.startOffset += 7;
        await this.load();
    }

    async thisWeek() {
        this.state.startOffset = 0;
        await this.load();
    }

    dayLabel(iso) {
        return new Date(iso + "T12:00:00").toLocaleDateString(
            "id-ID", { weekday: "short" });
    }

    dateLabel(iso) {
        return new Date(iso + "T12:00:00").toLocaleDateString(
            "id-ID", { day: "2-digit", month: "short", year: "2-digit" });
    }

    cellClass(available) {
        if (available === null || available === undefined) {
            return "rp_cell da_na";
        }
        if (available <= 0) {
            return "rp_cell da_zero";
        }
        return "rp_cell";
    }

    cellText(available) {
        if (available === null || available === undefined) {
            return "-";
        }
        return String(available);
    }
}

HotelDetailAvailability.template = "hotel.DetailAvailability";

registry.category("actions").add("hotel.detail_availability", HotelDetailAvailability);

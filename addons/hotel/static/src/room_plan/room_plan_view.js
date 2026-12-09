/** @odoo-module **/

import { Component, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

/**
 * Room Plan: grid kamar x tanggal (hari ini s/d +6).
 * Data dihitung di model `hotel.room.get_room_plan`; komponen ini
 * hanya menggambar dan membuka form reservasi saat sel diklik.
 */
export class HotelRoomPlan extends Component {
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            loading: true,
            startOffset: 0,
            dates: [],
            rooms: [],
        });
        this.load();
    }

    async load() {
        this.state.loading = true;
        const start = new Date();
        start.setHours(12, 0, 0, 0); // hindari geser tanggal karena zona waktu
        start.setDate(start.getDate() + this.state.startOffset);
        const startIso = `${start.getFullYear()}-${String(start.getMonth() + 1).padStart(2, "0")}-${String(start.getDate()).padStart(2, "0")}`;
        const data = await this.orm.call(
            "hotel.room", "get_room_plan", [], { start_date: startIso });
        this.state.dates = data.dates;
        this.state.rooms = data.rooms;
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
            "id-ID", { day: "2-digit", month: "short" });
    }

    cellClass(cell, room) {
        if (room.out_of_order) {
            return "rp_cell rp_ooo";
        }
        if (!cell.reservation_id) {
            return "rp_cell";
        }
        if (cell.state === "check_in") {
            return "rp_cell rp_inhouse";
        }
        if (cell.state === "confirmed") {
            return "rp_cell rp_confirmed";
        }
        return "rp_cell rp_pending";
    }

    openReservation(cell) {
        if (!cell.reservation_id) {
            return;
        }
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "hotel.reservation",
            res_id: cell.reservation_id,
            views: [[false, "form"]],
            target: "current",
        });
    }
}

HotelRoomPlan.template = "hotel.RoomPlan";

registry.category("actions").add("hotel.room_plan", HotelRoomPlan);

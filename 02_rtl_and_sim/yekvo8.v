// =============================================================================
// YEKVO8051 — 8-ISA Dot-Product Processor Core (yekvo8)
// Derived from YEKVO8051_8ISA_TO_DATAPATH_COLAB (CELL11) + 8051_6cell
// Scope: 8 original 8051 encodings (E6, 87 F0, A4, 25 30, F5 30, 08, 09, DA F4)
//        128x8 Data RAM (bank 0 aliases R0/R1/R2), SFR B (F0H), A, PSW, 16-bit PC
//        4-state multicycle FSM (FETCH, DECODE, OPERAND, EXECUTE)
//        Shared 8-bit ALU (ADD/INC/DEC) + 8x8 unsigned multiplier
// =============================================================================

module yekvo8 (
    input  wire        clk,
    input  wire        rst,
    input  wire        run,
    input  wire        host_we,
    input  wire [6:0]  host_addr,
    input  wire [7:0]  host_data,
    output wire [15:0] code_addr,
    input  wire [7:0]  code_data,
    output reg  [15:0] pc,
    output reg  [7:0]  a,
    output reg  [7:0]  b,
    output reg  [7:0]  psw,
    output wire [7:0]  r0,
    output wire [7:0]  r1,
    output wire [7:0]  r2,
    output wire [7:0]  sum8,
    output reg         retired,
    output reg         trap
);
    localparam [1:0] FETCH   = 2'd0,
                     DECODE  = 2'd1,
                     OPERAND = 2'd2,
                     EXECUTE = 2'd3;

    reg [1:0] state;
    reg [7:0] ir, operand;
    reg [7:0] ram [0:127];

    assign r0        = ram[0];
    assign r1        = ram[1];
    assign r2        = ram[2];
    assign sum8      = ram[48];
    assign code_addr = pc;

    // Address selection and datapath combinational operations.
    wire        direct_ok    = (operand < 8'h80) || (operand == 8'hF0);
    wire [7:0]  direct_value = (operand == 8'hF0) ? b : ram[operand[6:0]];
    wire [15:0] product      = {8'b0, a} * {8'b0, b};
    wire [7:0]  alu_lhs      = (ir == 8'h08) ? r0 :
                               (ir == 8'h09) ? r1 :
                               (ir == 8'hDA) ? r2 : a;
    wire [7:0]  alu_rhs      = (ir == 8'h25) ? direct_value :
                               (ir == 8'hDA) ? 8'hFF : 8'h01;
    wire [8:0]  alu_wide     = {1'b0, alu_lhs} + {1'b0, alu_rhs};
    wire [7:0]  alu_result   = alu_wide[7:0];
    wire [4:0]  aux_sum      = {1'b0, a[3:0]} + {1'b0, direct_value[3:0]};
    wire        ov_add       = (~(a[7] ^ direct_value[7])) & (a[7] ^ alu_result[7]);
    wire [15:0] signed_rel   = {{8{operand[7]}}, operand};
    wire [15:0] pc_target    = pc + signed_rel;

    always @(posedge clk) begin
        if (rst) begin
            pc      <= 16'd0;
            a       <= 8'd0;
            b       <= 8'd0;
            psw     <= 8'd0;
            state   <= FETCH;
            ir      <= 8'd0;
            operand <= 8'd0;
            retired <= 1'b0;
            trap    <= 1'b0;
        end else begin
            retired <= 1'b0;
            if (!trap) begin
                case (state)
                    FETCH: begin
                        if (!run) begin
                            if (host_we) ram[host_addr] <= host_data;
                        end else begin
                            ir    <= code_data;
                            pc    <= pc + 16'd1;
                            state <= DECODE;
                        end
                    end
                    DECODE: begin
                        case (ir)
                            8'h87, 8'h25, 8'hF5, 8'hDA: state <= OPERAND;
                            8'hE6, 8'hA4, 8'h08, 8'h09: state <= EXECUTE;
                            default: trap <= 1'b1;
                        endcase
                    end
                    OPERAND: begin
                        operand <= code_data;
                        pc      <= pc + 16'd1;
                        state   <= EXECUTE;
                    end
                    EXECUTE: begin
                        state <= FETCH;
                        case (ir)
                            8'hE6: if (r0[7]) trap <= 1'b1; else begin
                                a       <= ram[r0[6:0]];
                                psw[0]  <= ^ram[r0[6:0]];
                                retired <= 1'b1;
                            end
                            8'h87: if (r1[7] || !direct_ok) trap <= 1'b1; else begin
                                if (operand == 8'hF0) b <= ram[r1[6:0]];
                                else ram[operand[6:0]] <= ram[r1[6:0]];
                                retired <= 1'b1;
                            end
                            8'hA4: begin
                                a       <= product[7:0];
                                b       <= product[15:8];
                                psw[7]  <= 1'b0;
                                psw[2]  <= |product[15:8];
                                psw[0]  <= ^product[7:0];
                                retired <= 1'b1;
                            end
                            8'h25: if (!direct_ok) trap <= 1'b1; else begin
                                a       <= alu_result;
                                psw[7]  <= alu_wide[8];
                                psw[6]  <= aux_sum[4];
                                psw[2]  <= ov_add;
                                psw[0]  <= ^alu_result;
                                retired <= 1'b1;
                            end
                            8'hF5: if (!direct_ok) trap <= 1'b1; else begin
                                if (operand == 8'hF0) b <= a;
                                else ram[operand[6:0]] <= a;
                                retired <= 1'b1;
                            end
                            8'h08: begin
                                ram[0]  <= alu_result;
                                retired <= 1'b1;
                            end
                            8'h09: begin
                                ram[1]  <= alu_result;
                                retired <= 1'b1;
                            end
                            8'hDA: begin
                                ram[2]  <= alu_result;
                                if (alu_result != 8'd0) pc <= pc_target;
                                retired <= 1'b1;
                            end
                            default: trap <= 1'b1;
                        endcase
                    end
                    default: trap <= 1'b1;
                endcase
            end
        end
    end
endmodule

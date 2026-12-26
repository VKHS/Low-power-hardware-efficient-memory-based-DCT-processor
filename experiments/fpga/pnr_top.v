// Registers around the design under test, four pins: a shift register feeds the inputs, the outputs
// go through two XOR stages.  Every timed path that can be critical lies inside the design.
module pnr_top #(
    parameter W       = 14,
    parameter SS      = 0,          // 1: safe scaling after all three stages (W < 11 with 8-bit samples)
    parameter MR_MODE = 0,
    parameter ARCH    = 1,
    parameter W_COL   = 16          // word length of the column processor (TWOD)
) (
    input  wire clk,
    input  wire rst_in,
    input  wire d,
    output reg  q
);
    reg [1:0] rs;
    reg [9:0] sh;
    reg       rst, ce, vi;
    reg signed [7:0] xi;
    wire       vo;
    wire [5:0] io;
`ifdef TWOD
    localparam N = 12;
`else
    localparam N = W;
`endif
    wire signed [N-1:0] yo;
    reg [N+6:0] o1;
    reg [3:0]   o2;
    always @(posedge clk) begin
        rs  <= {rs[0], rst_in};
        rst <= rs[1];
        sh  <= {sh[8:0], d};
        ce  <= sh[9];
        vi  <= sh[8];
        xi  <= sh[7:0];
        o1  <= {vo, io, yo};
        o2  <= {^o1[N+6:12], ^o1[11:8], ^o1[7:4], ^o1[3:0]};
        q   <= ^o2;
    end
`ifdef TWOD
    dct2d_8x8 #(.W_ROW(W), .W_COL(W_COL), .SS1_ROW(SS), .SS2_ROW(SS), .SS3_ROW(SS), .MR_MODE(MR_MODE), .ARCH(ARCH)) dut (
        .clk(clk), .rst(rst), .ce(ce), .in_valid(vi), .in_data(xi), .out_valid(vo), .out_u(io[2:0]), .out_v(io[5:3]), .out_data(yo));
`else
    assign io[5:4] = 2'd0;
    dct8_core #(.W(W), .SS1(SS), .SS2(SS), .SS3(SS), .MR_MODE(MR_MODE), .ARCH(ARCH)) dut (
        .clk(clk), .rst(rst), .ce(ce), .in_valid(vi), .in_data(xi), .out_valid(vo), .out_index(io[2:0]), .out_last(io[3]), .out_data(yo));
`endif
endmodule

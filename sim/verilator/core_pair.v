// Both architectures of the 8-point processor on the same inputs.
module core_pair #(
    parameter W = 14,
    parameter SS = 0,
    parameter MR_MODE = 0
) (
    input  wire              clk, rst, ce, in_valid,
    input  wire signed [7:0] in_data,
    output wire              out_valid,
    output wire [2:0]        out_index,
    output wire signed [W-1:0] out_data,
    output wire              same
);
    wire v0, l0, l1; wire [2:0] i0; wire signed [W-1:0] d0;
    dct8_core #(.W(W), .SS1(SS), .SS2(SS), .SS3(SS), .MR_MODE(MR_MODE), .ARCH(1)) u_1 (
        .clk(clk), .rst(rst), .ce(ce), .in_valid(in_valid), .in_data(in_data), .out_valid(out_valid), .out_index(out_index), .out_last(l1), .out_data(out_data));
    dct8_core #(.W(W), .SS1(SS), .SS2(SS), .SS3(SS), .MR_MODE(MR_MODE), .ARCH(0)) u_0 (
        .clk(clk), .rst(rst), .ce(ce), .in_valid(in_valid), .in_data(in_data), .out_valid(v0), .out_index(i0), .out_last(l0), .out_data(d0));
    assign same = {out_valid, out_index, l1} == {v0, i0, l0} && (!out_valid || out_data == d0);
endmodule

// Both Table 1 rotation units side by side: the folded one (cordic2_t1) and the direct one (cordic2_mr).
module rotation_pair #(
    parameter W = 8
) (
    input  wire                clk,
    input  wire [1:0]          k,
    input  wire signed [W-1:0] u,
    input  wire signed [W-1:0] v,
    output wire signed [W-1:0] fu, fv,      // folded
    output wire signed [W-1:0] du, dv       // direct
);
    cordic2_t1 #(.W(W)) u_f (.clk(clk), .ce(1'b1), .issue(1'b1), .k(k), .u(u), .v(v), .u_out(fu), .v_out(fv));
    cordic2_mr #(.W(W), .G(3), .MR_MODE(0), .STYLE(0)) u_d (.clk(clk), .ce(1'b1), .issue(1'b1), .k(k), .u(u), .v(v), .u_out(du), .v_out(dv));
endmodule

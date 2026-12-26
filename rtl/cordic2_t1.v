// ============================================================================
// cordic2_t1.v -- central CORDIC unit for the micro-rotations of Table 1, folded
// ----------------------------------------------------------------------------
// The same words on the same clocks as the Table 1 mode of cordic2_mr.v with
// G = 3, from fewer adders.  Two sums are shared by the three angles,
//     p = 2u - v,   q = u + 2v,
// and both coordinates then have one form, F(p, u) and F(q, v):
//     k = 1 (10 + j2) :  2p + 6u  =  p + p   + 8u  - 2u
//     k = 2 (50 + j21): 21p + 8u  =  p + 4p  + 8u  + 16p
//     k = 3 (50 + j33): 33p - 16u =  p + 32p - 16u
// Radius scale-down: with w = F (k = 1) or F / 8 (k = 2, 3) every term is w
// shifted further, so one operand of every adder comes straight from the
// register or from the adder before it:
//     k = 1 :  w - w/4  + w/32  + w/256
//     k = 2 :  w + w/4  - w/16  - w/128
//     k = 3 :  w + w/16 + w/128 - w/512
// Each term is rounded by itself, as in the model.  Its rounding bit is the
// carry-in of its adder; the one bit that is left over joins the rounding of
// the result.  Sixteen carry chains instead of twenty-eight, no multiplier.
// ============================================================================

// s = d + e + c on one carry chain (c enters below the LSB)
module dct8_addc #(
    parameter N = 8
) (
    input  wire signed [N-1:0] d,
    input  wire signed [N-1:0] e,
    input  wire                c,
    output wire signed [N-1:0] s
);
    wire unused;
    assign {s, unused} = {d, 1'b0} - {~e, ~c};
endmodule


// F(p, u): the exact rotation of one coordinate
module dct8_t1_turn #(
    parameter N = 21
) (
    input  wire signed [N-1:0] p,
    input  wire signed [N-1:0] u,
    input  wire                k1,
    input  wire                k2,
    output wire signed [N-1:0] z
);
    wire signed [N-1:0] s1, s2;
    wire signed [N-1:0] e1 = k1 ? p : (k2 ? (p <<< 2) : (p <<< 5));
    wire signed [N-1:0] e2 = (k1 | k2) ? (u <<< 3) : ~(u <<< 4);
    wire signed [N-1:0] e3 = k1 ? ~(u <<< 1) : (k2 ? (p <<< 4) : {N{1'b0}});
    dct8_addc #(.N(N)) u_1 (.d(p),  .e(e1), .c(1'b0),       .s(s1));
    dct8_addc #(.N(N)) u_2 (.d(s1), .e(e2), .c(~(k1 | k2)), .s(s2));
    dct8_addc #(.N(N)) u_3 (.d(s2), .e(e3), .c(k1),         .s(z));
endmodule


// radius scale-down of one coordinate, each term rounded half up, the sum half to even
module dct8_t1_scale #(
    parameter N = 21,
    parameter W = 14
) (
    input  wire signed [N-1:0] w,        // F or F / 8
    input  wire                half,     // the bit below w (0 for k = 1)
    input  wire                k1,
    input  wire                k2,
    output wire signed [W-1:0] y
);
    wire signed [N-1:0] r1, r2, r3;
    //                                     k = 1              k = 2              k = 3
    wire signed [N-1:0] e1 = k1 ? ~(w >>> 2) : (k2 ?  (w >>> 2) : (w >>> 4));
    wire                c1 = k1 ? ~w[1]      : (k2 ?  w[1]      : w[3]);
    wire signed [N-1:0] e2 = k1 ?  (w >>> 5) : (k2 ? ~(w >>> 4) : (w >>> 7));
    wire                c2 = k1 ?  w[4]      : (k2 ? ~w[3]      : w[6]);
    wire signed [N-1:0] e3 = k1 ?  (w >>> 8) : (k2 ? ~(w >>> 7) : ~(w >>> 9));
    wire                c3 = k1 ?  w[7]      : (k2 ? ~w[6]      : ~w[8]);
    dct8_addc #(.N(N)) u_1 (.d(w),  .e(e1), .c(c1), .s(r1));
    dct8_addc #(.N(N)) u_2 (.d(r1), .e(e2), .c(c2), .s(r2));
    dct8_addc #(.N(N)) u_3 (.d(r2), .e(e3), .c(c3), .s(r3));
    // result = round half to even of (r3 + half) / 8: either the bit runs through the three
    // fraction bits (then they are zero and nothing is left to round) or it changes the rounding
    wire [3:0] low = {1'b0, r3[2:0]} + {3'd0, half};
    wire       up  = low[3] | (low[2] & (low[1] | low[0] | r3[3]));
    wire signed [N-1:0] t = r3 >>> 3;
    wire signed [N-1:0] o;
    dct8_addc #(.N(N)) u_o (.d(t), .e({N{1'b0}}), .c(up), .s(o));
    assign y = o[W-1:0];
endmodule


module cordic2_t1 #(
    parameter W = 14
) (
    input  wire                clk,
    input  wire                ce,
    input  wire                issue,
    input  wire [1:0]          k,
    input  wire signed [W-1:0] u,
    input  wire signed [W-1:0] v,
    output wire signed [W-1:0] u_out,
    output wire signed [W-1:0] v_out
);
    localparam N = W + 7;                                    // |a| + |b| < 2^7
    wire signed [N-1:0] ue = u;
    wire signed [N-1:0] ve = v;
    wire signed [N-1:0] p  = (ue <<< 1) - ve;
    wire signed [N-1:0] q  = (ve <<< 1) + ue;
    wire k1 = (k == 2'd1);
    wire k2 = (k == 2'd2);
    wire signed [N-1:0] zx, zy;
    dct8_t1_turn #(.N(N)) u_tx (.p(p), .u(ue), .k1(k1), .k2(k2), .z(zx));
    dct8_t1_turn #(.N(N)) u_ty (.p(q), .u(ve), .k1(k1), .k2(k2), .z(zy));

    reg signed [N-1:0] xr, yr;
    reg                xh, yh, kr1, kr2;
    always @(posedge clk) begin
        if (ce && issue) begin
            xr  <= k1 ? zx : (zx >>> 3);
            yr  <= k1 ? zy : (zy >>> 3);
            xh  <= ~k1 & zx[2];
            yh  <= ~k1 & zy[2];
            kr1 <= k1;
            kr2 <= k2;
        end
    end
    dct8_t1_scale #(.N(N), .W(W)) u_sx (.w(xr), .half(xh), .k1(kr1), .k2(kr2), .y(u_out));
    dct8_t1_scale #(.N(N), .W(W)) u_sy (.w(yr), .half(yh), .k1(kr1), .k2(kr2), .y(v_out));
endmodule

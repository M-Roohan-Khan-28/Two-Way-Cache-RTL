// Combinational miter for the three drive-strength substitutions.
module cell_check(input a,b,c,d, output mismatch);
    wire n31,n32,n41,n42,s1,s2;
    sky130_fd_sc_hd__nor3_1 n3a(.A(a),.B(b),.C(c),.Y(n31));
    sky130_fd_sc_hd__nor3_2 n3b(.A(a),.B(b),.C(c),.Y(n32));
    sky130_fd_sc_hd__nor4_1 n4a(.A(a),.B(b),.C(c),.D(d),.Y(n41));
    sky130_fd_sc_hd__nor4_2 n4b(.A(a),.B(b),.C(c),.D(d),.Y(n42));
    sky130_fd_sc_hd__lpflow_isobufsrc_1 sa(.A(a),.SLEEP(b),.X(s1));
    sky130_fd_sc_hd__lpflow_isobufsrc_2 sb(.A(a),.SLEEP(b),.X(s2));
    assign mismatch = (n31 ^ n32) | (n41 ^ n42) | (s1 ^ s2);
endmodule

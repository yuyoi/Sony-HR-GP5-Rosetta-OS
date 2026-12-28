; BOOT LOG (tools/rosetta_build.py gp5 --bootlog): a diagnostic build. Every call on the power-on path goes through
; bl_go (page 0) / a 7-byte twin at BL_G1 (page 1), which logs a step number, then runs the original call. The step
; stays on the LCD ("BOOT nn TICK nn", top left) and in battery RAM 0x479F0 (= DDS LOG on an HR-MP5 build's ABOUT page).
; TICK = where Sony's 5 ms tick is, 0 = not inside it. The table bl_tab (call site + 3, target, step) is generated.
        .equ BL_STEP, 0x79F0
        .equ BL_TICK, 0x79F1
        .equ BL_DONE, 0x79F2
        .equ BL_POS, 0x05F0              ; text layer, row 0 (shadow RAM 0x40000 + this, LCD VRAM this)
        .equ BL_LEN, 15

bl_go:  MOV.W   R0,@-SP                  ; room for the target: RTS pops it, then the call's own return address is on top
        PJSR    @bl_disp
        RTS

bl_disp:                                 ; stack: DP 0, R0-R5 2, SR 14, PJSR 16, target 20, return address 22
        .db     0xBF, 0x98               ; STC.W SR,@-SP
        .db     0x0C, 0x07, 0x00, 0x88   ; LDC.W #0x0700,SR
        STM.W   (R0-R5),@-SP
        STC.B   DP,R0
        MOV.W   R0,@-SP
        LDC.B   #0,DP
        MOV.W   @(22,SP),R1
        MOV.W   #bl_tab,R2
bld1:   MOV.W   @R2+,R0
        CMP.W   R0,R1
        BEQ     bld2
        ADD.W   #4,R2
        BRA     bld1
bld2:   MOV.W   @R2+,R0
        MOV.W   R0,@(20,SP)
        MOV.W   @R2,R3
        JSR     @bl_mark
bl_out: MOV.W   @SP+,R0
        LDC.B   R0,DP
        LDM.W   @SP+,(R0-R5)
        .db     0xCF, 0x88               ; LDC.W @SP+,SR
        PRTS

bl_tick0:                                ; end of Sony's tick (replaces its LDC.B #0,DP at 0x0523)
        PJSR    @bl_t0
        LDC.B   #0,DP
        RTS
bl_t0:  .db     0xBF, 0x98
        .db     0x0C, 0x07, 0x00, 0x88
        STM.W   (R0-R5),@-SP
        STC.B   DP,R0
        MOV.W   R0,@-SP
        MOV.W   #0x80,R3
        JSR     @bl_mark
        JMP     @bl_out

bl_done:                                 ; Sony's PLAY entry: the boot is through
        LDC.B   #4,DP
        MOV.B   #99,@BL_STEP
        MOV.B   #1,@BL_DONE
        JMP     @ros_entry

bl_mark:                                 ; R3 = step, or 0x80 + tick step
        LDC.B   #4,DP
        CMP.W   #1,R3
        BNE     blm1
        CLR.B   @BL_DONE
        CLR.B   @BL_TICK
blm1:   TST.B   @BL_DONE
        BNE     blm9
        BTST.B  #7,R3
        BEQ     blm2
        BCLR.B  #7,R3
        MOV.B   R3,@BL_TICK
        BRA     blm3
blm2:   MOV.B   R3,@BL_STEP
blm3:   CMP.B   #BL_LCDOK,@BL_STEP       ; the LCD controller is not set up before this step
        BCS     blm9
        MOV.W   #bl_txt,R1               ; text -> shadow RAM (EP / DP: R0-R3 use DP)
        MOV.W   #BL_POS,R2
        MOV.W   #BL_LEN,R5
blm4:   LDC.B   #0,DP
        MOV.B   @R1+,R0
        LDC.B   #4,DP
        MOV.B   R0,@R2+
        SUB.W   #1,R5
        BNE     blm4
        CLR.W   R0
        MOV.B   @BL_STEP,R0
        DIVXU.B #10,R0                   ; low = tens, high = units
        ADD.W   #0x3030,R0
        MOV.B   R0,@BL_POS+5
        SWAP.B  R0
        MOV.B   R0,@BL_POS+6
        CLR.W   R0
        MOV.B   @BL_TICK,R0
        DIVXU.B #10,R0
        ADD.W   #0x3030,R0
        MOV.B   R0,@BL_POS+13
        SWAP.B  R0
        MOV.B   R0,@BL_POS+14
        MOV.W   #BL_POS,R2               ; shadow -> LCD
        MOV.W   R2,R0
        JSR     @bl_cur
        MOV.W   #BL_LEN,R5
blm5:   LDC.B   #4,DP
        MOV.B   @R2+,R0
        LDC.B   #0,DP
        MOV.B   R0,@0xFD30
        SUB.W   #1,R5
        BNE     blm5
        MOV.W   @0xFDD8,R0               ; Sony's refresh goes on where it was
        JSR     @bl_cur
blm9:   RTS

bl_cur: LDC.B   #0,DP                    ; cursor = R0, write mode
        MOV.B   #0x46,@0xFD31
        NOP
        MOV.B   R0,@0xFD30
        SWAP.B  R0
        MOV.B   R0,@0xFD30
        MOV.B   #0x4C,@0xFD31
        MOV.B   #0x42,@0xFD31
        RTS
bl_txt: .db     "BOOT 00 TICK 00"
        .align  2

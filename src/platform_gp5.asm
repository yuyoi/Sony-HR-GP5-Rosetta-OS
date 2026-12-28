; HR-GP5 Ver1.03 (stock EPROM GP5-E1) addresses used by Rosetta. Assembled before rosetta.asm.
        .equ ui_dispatch, 0x0672
        .equ key_bypass, 0x0824
        .equ key_meter_tune, 0x0960
        .equ scr_save, 0x3198
        .equ scr_system_select, 0x481F
        .equ draw_begin, 0x04C5
        .equ draw_end, 0x04CD
        .equ ui_poll_a, 0x1B03
        .equ ui_poll_b, 0x0790
        .equ ui_after_draw, 0x43AD
        .equ FONT, 0xA7C2                ; small 7-row font, 7 bytes per char
        .equ EDTAB, 0x8044               ; EDIT page-set table: 8 B per effect id (descriptor.w + 6-char name)
        .equ SONY_TICK, 0x04FD           ; Sony's 5 ms tick handler (vector 0xC0)
        .equ CWRITE_P1, 0x1F598          ; page-1 stub: JSR @coefficient routine ; PRTS
        .equ NBLK, 6                     ; effect blocks A-F
        .equ LFO_DEF_BLOCK, 5            ; F (HALL)
        .equ HAS_MSRC, 1                 ; DSP meter SOURCE (c(05) = meter pointer, verified in the GP5 DSP program)
        .equ INPUT_ROWS, 5
        .equ HAS_KEYS, 1                 ; DDS-DSP SAMPLER (src/keys.asm): Sony TMS57002 routine addresses below
        .equ SONY_CW_CONT, 0x156B8       ; 0x156B3 coefficient write (R1, R4:R5), after its MOV.B #4,@FD10
        .equ SONY_CW_SKIP, 0x156EF       ;   its RTS
        .equ SONY_CW2_CONT, 0x1563F      ; 0x15638 coefficient write (FE05 / FE06 / FE08)
        .equ SONY_CW2_SKIP, 0x15680      ;   MOV.W @SP+,R0 ; RTS
        .equ SONY_PL_CONT, 0x155EE       ; 0x155E9 program load (PLOAD), EP:R5 data, FP = count - 1
        .equ SONY_CL_CONT, 0x155DB       ; 0x155D6 coefficient-memory load (PLOAD + CLOAD)
        .equ SONY_LD_SKIP, 0x1562E       ;   their RTS
        .equ SONY_FP_CONT, 0x15598       ; 0x15593 program fill (blank words after a short block)
        .equ SONY_FC_CONT, 0x15585       ; 0x15580 coefficient fill
        .equ SONY_FL_SKIP, 0x155D5       ;   their RTS
        .equ SONY_MR_CONT, 0x14DA6       ; 0x14DA1 meter read (waits for TMS57002 host data)
        .equ SONY_MR_SKIP, 0x14D95       ;   Sony's own skip: CLR R4, CLR R5, RTS
        .equ SONY_TN_CONT, 0x14EDF       ; 0x14EDA tick pitch read (block D type 0x0A + DSP copy 0x41395 = 2)
        .equ SONY_TN_SKIP, 0x14EFB       ;   its RTS
        .equ SONY_TN2_CONT, 0x150E5      ; 0x150E0 tick host read (block D type 0xFF)
        .equ SONY_TN2_SKIP, 0x150F6      ;   its RTS
        .equ KST_CW, 0x1FFD7             ; page-1 stubs past the gates (tools/rosetta_build.py writes them)
        .equ KST_PL, 0x1FFE1
        .equ KST_CL, 0x1FFEB
        .equ KF_1, 0x3D                  ; effect-type bytes (blocks A, B, D, E; Sony's lists at 0x15B76)
        .equ KF_2, 0x45                  ;   keys_unload flips them in Sony's DSP copy
        .equ KF_3, 0x5D
        .equ KF_4, 0x79
        .equ THRU_SI1, 0                 ; Sony's GP5 programs: so0 = 0.63 si0 only (si1 goes to so1, IC502's send)

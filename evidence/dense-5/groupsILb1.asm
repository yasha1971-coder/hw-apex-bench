
bench-heavy-register:     file format elf64-x86-64


Disassembly of section .init:

Disassembly of section .plt:

Disassembly of section .text:

000000000040a040 <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)>:
  40a040:	f3 0f 1e fa          	endbr64
  40a044:	55                   	push   rbp
  40a045:	48 89 f8             	mov    rax,rdi
  40a048:	49 89 c8             	mov    r8,rcx
  40a04b:	48 89 f7             	mov    rdi,rsi
  40a04e:	48 89 e5             	mov    rbp,rsp
  40a051:	41 57                	push   r15
  40a053:	41 56                	push   r14
  40a055:	41 55                	push   r13
  40a057:	41 54                	push   r12
  40a059:	53                   	push   rbx
  40a05a:	48 83 e4 e0          	and    rsp,0xffffffffffffffe0
  40a05e:	48 8b 08             	mov    rcx,QWORD PTR [rax]
  40a061:	4c 8b 48 08          	mov    r9,QWORD PTR [rax+0x8]
  40a065:	4c 8b 58 10          	mov    r11,QWORD PTR [rax+0x10]
  40a069:	4c 8b 50 18          	mov    r10,QWORD PTR [rax+0x18]
  40a06d:	44 8b 68 20          	mov    r13d,DWORD PTR [rax+0x20]
  40a071:	48 39 ce             	cmp    rsi,rcx
  40a074:	76 1c                	jbe    40a092 <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0x52>
  40a076:	48 89 d6             	mov    rsi,rdx
  40a079:	0f b6 11             	movzx  edx,BYTE PTR [rcx]
  40a07c:	48 8b 14 d6          	mov    rdx,QWORD PTR [rsi+rdx*8]
  40a080:	48 89 d3             	mov    rbx,rdx
  40a083:	48 c1 eb 20          	shr    rbx,0x20
  40a087:	f7 c3 00 00 02 00    	test   ebx,0x20000
  40a08d:	75 29                	jne    40a0b8 <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0x78>
  40a08f:	c5 f8 77             	vzeroupper
  40a092:	44 89 68 20          	mov    DWORD PTR [rax+0x20],r13d
  40a096:	48 89 08             	mov    QWORD PTR [rax],rcx
  40a099:	4c 89 48 08          	mov    QWORD PTR [rax+0x8],r9
  40a09d:	4c 89 58 10          	mov    QWORD PTR [rax+0x10],r11
  40a0a1:	4c 89 50 18          	mov    QWORD PTR [rax+0x18],r10
  40a0a5:	48 8d 65 d8          	lea    rsp,[rbp-0x28]
  40a0a9:	5b                   	pop    rbx
  40a0aa:	41 5c                	pop    r12
  40a0ac:	41 5d                	pop    r13
  40a0ae:	41 5e                	pop    r14
  40a0b0:	41 5f                	pop    r15
  40a0b2:	5d                   	pop    rbp
  40a0b3:	c3                   	ret
  40a0b4:	0f 1f 40 00          	nop    DWORD PTR [rax+0x0]
  40a0b8:	41 23 11             	and    edx,DWORD PTR [r9]
  40a0bb:	83 c2 21             	add    edx,0x21
  40a0be:	f7 c3 00 00 01 00    	test   ebx,0x10000
  40a0c4:	41 0f 45 d5          	cmovne edx,r13d
  40a0c8:	41 89 d4             	mov    r12d,edx
  40a0cb:	4d 39 e0             	cmp    r8,r12
  40a0ce:	72 bf                	jb     40a08f <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0x4f>
  40a0d0:	44 0f b6 eb          	movzx  r13d,bl
  40a0d4:	c4 c1 7a 6f 03       	vmovdqu xmm0,XMMWORD PTR [r11]
  40a0d9:	4d 89 e6             	mov    r14,r12
  40a0dc:	4f 8d 3c 2a          	lea    r15,[r10+r13*1]
  40a0e0:	49 f7 de             	neg    r14
  40a0e3:	4d 01 eb             	add    r11,r13
  40a0e6:	c4 c1 7a 7f 02       	vmovdqu XMMWORD PTR [r10],xmm0
  40a0eb:	c4 81 7e 6f 0c 37    	vmovdqu ymm1,YMMWORD PTR [r15+r14*1]
  40a0f1:	c4 c1 7e 7f 0f       	vmovdqu YMMWORD PTR [r15],ymm1
  40a0f6:	4c 8d 79 01          	lea    r15,[rcx+0x1]
  40a0fa:	4c 89 7c 24 f8       	mov    QWORD PTR [rsp-0x8],r15
  40a0ff:	49 89 df             	mov    r15,rbx
  40a102:	0f b6 df             	movzx  ebx,bh
  40a105:	49 01 da             	add    r10,rbx
  40a108:	0f b6 59 01          	movzx  ebx,BYTE PTR [rcx+0x1]
  40a10c:	49 c1 ef 18          	shr    r15,0x18
  40a110:	4d 01 f9             	add    r9,r15
  40a113:	4c 8b 2c de          	mov    r13,QWORD PTR [rsi+rbx*8]
  40a117:	4c 89 eb             	mov    rbx,r13
  40a11a:	48 c1 eb 20          	shr    rbx,0x20
  40a11e:	f7 c3 00 00 02 00    	test   ebx,0x20000
  40a124:	75 1a                	jne    40a140 <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0x100>
  40a126:	48 8b 4c 24 f8       	mov    rcx,QWORD PTR [rsp-0x8]
  40a12b:	41 89 d5             	mov    r13d,edx
  40a12e:	c5 f8 77             	vzeroupper
  40a131:	e9 5c ff ff ff       	jmp    40a092 <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0x52>
  40a136:	66 2e 0f 1f 84 00 00 	cs nop WORD PTR [rax+rax*1+0x0]
  40a13d:	00 00 00
  40a140:	45 8b 39             	mov    r15d,DWORD PTR [r9]
  40a143:	f7 c3 00 00 01 00    	test   ebx,0x10000
  40a149:	75 15                	jne    40a160 <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0x120>
  40a14b:	45 21 fd             	and    r13d,r15d
  40a14e:	45 8d 65 21          	lea    r12d,[r13+0x21]
  40a152:	4d 39 e0             	cmp    r8,r12
  40a155:	72 cf                	jb     40a126 <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0xe6>
  40a157:	4d 89 e6             	mov    r14,r12
  40a15a:	44 89 e2             	mov    edx,r12d
  40a15d:	49 f7 de             	neg    r14
  40a160:	c4 c1 7a 6f 13       	vmovdqu xmm2,XMMWORD PTR [r11]
  40a165:	44 0f b6 eb          	movzx  r13d,bl
  40a169:	4f 8d 3c 2a          	lea    r15,[r10+r13*1]
  40a16d:	4d 01 eb             	add    r11,r13
  40a170:	c4 c1 7a 7f 12       	vmovdqu XMMWORD PTR [r10],xmm2
  40a175:	c4 81 7e 6f 1c 37    	vmovdqu ymm3,YMMWORD PTR [r15+r14*1]
  40a17b:	4c 8d 71 02          	lea    r14,[rcx+0x2]
  40a17f:	c4 c1 7e 7f 1f       	vmovdqu YMMWORD PTR [r15],ymm3
  40a184:	49 89 df             	mov    r15,rbx
  40a187:	0f b6 df             	movzx  ebx,bh
  40a18a:	49 01 da             	add    r10,rbx
  40a18d:	0f b6 59 02          	movzx  ebx,BYTE PTR [rcx+0x2]
  40a191:	49 c1 ef 18          	shr    r15,0x18
  40a195:	4d 01 f9             	add    r9,r15
  40a198:	4c 8b 3c de          	mov    r15,QWORD PTR [rsi+rbx*8]
  40a19c:	4c 89 fb             	mov    rbx,r15
  40a19f:	48 c1 eb 20          	shr    rbx,0x20
  40a1a3:	f7 c3 00 00 02 00    	test   ebx,0x20000
  40a1a9:	75 15                	jne    40a1c0 <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0x180>
  40a1ab:	41 89 d5             	mov    r13d,edx
  40a1ae:	4c 89 f1             	mov    rcx,r14
  40a1b1:	c5 f8 77             	vzeroupper
  40a1b4:	e9 d9 fe ff ff       	jmp    40a092 <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0x52>
  40a1b9:	0f 1f 80 00 00 00 00 	nop    DWORD PTR [rax+0x0]
  40a1c0:	45 8b 29             	mov    r13d,DWORD PTR [r9]
  40a1c3:	44 89 6c 24 f8       	mov    DWORD PTR [rsp-0x8],r13d
  40a1c8:	41 89 d5             	mov    r13d,edx
  40a1cb:	f7 c3 00 00 01 00    	test   ebx,0x10000
  40a1d1:	75 0f                	jne    40a1e2 <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0x1a2>
  40a1d3:	44 8b 64 24 f8       	mov    r12d,DWORD PTR [rsp-0x8]
  40a1d8:	45 21 fc             	and    r12d,r15d
  40a1db:	41 83 c4 21          	add    r12d,0x21
  40a1df:	4d 89 e5             	mov    r13,r12
  40a1e2:	4d 39 e0             	cmp    r8,r12
  40a1e5:	72 c4                	jb     40a1ab <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0x16b>
  40a1e7:	0f b6 d3             	movzx  edx,bl
  40a1ea:	c4 c1 7a 6f 23       	vmovdqu xmm4,XMMWORD PTR [r11]
  40a1ef:	49 f7 dc             	neg    r12
  40a1f2:	49 89 df             	mov    r15,rbx
  40a1f5:	4d 8d 34 12          	lea    r14,[r10+rdx*1]
  40a1f9:	49 01 d3             	add    r11,rdx
  40a1fc:	0f b6 df             	movzx  ebx,bh
  40a1ff:	49 c1 ef 18          	shr    r15,0x18
  40a203:	c4 c1 7a 7f 22       	vmovdqu XMMWORD PTR [r10],xmm4
  40a208:	c4 81 7e 6f 2c 26    	vmovdqu ymm5,YMMWORD PTR [r14+r12*1]
  40a20e:	49 01 da             	add    r10,rbx
  40a211:	4d 01 f9             	add    r9,r15
  40a214:	c4 c1 7e 7f 2e       	vmovdqu YMMWORD PTR [r14],ymm5
  40a219:	0f b6 51 03          	movzx  edx,BYTE PTR [rcx+0x3]
  40a21d:	4c 8d 71 03          	lea    r14,[rcx+0x3]
  40a221:	48 8b 1c d6          	mov    rbx,QWORD PTR [rsi+rdx*8]
  40a225:	48 89 da             	mov    rdx,rbx
  40a228:	48 c1 ea 20          	shr    rdx,0x20
  40a22c:	f7 c2 00 00 02 00    	test   edx,0x20000
  40a232:	74 1a                	je     40a24e <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0x20e>
  40a234:	45 8b 39             	mov    r15d,DWORD PTR [r9]
  40a237:	f7 c2 00 00 01 00    	test   edx,0x10000
  40a23d:	75 20                	jne    40a25f <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0x21f>
  40a23f:	41 21 df             	and    r15d,ebx
  40a242:	45 8d 67 21          	lea    r12d,[r15+0x21]
  40a246:	4c 89 e3             	mov    rbx,r12
  40a249:	4d 39 e0             	cmp    r8,r12
  40a24c:	73 0b                	jae    40a259 <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0x219>
  40a24e:	4c 89 f1             	mov    rcx,r14
  40a251:	c5 f8 77             	vzeroupper
  40a254:	e9 39 fe ff ff       	jmp    40a092 <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0x52>
  40a259:	49 f7 dc             	neg    r12
  40a25c:	41 89 dd             	mov    r13d,ebx
  40a25f:	c4 c1 7a 6f 33       	vmovdqu xmm6,XMMWORD PTR [r11]
  40a264:	0f b6 da             	movzx  ebx,dl
  40a267:	48 83 c1 04          	add    rcx,0x4
  40a26b:	4d 8d 34 1a          	lea    r14,[r10+rbx*1]
  40a26f:	49 01 db             	add    r11,rbx
  40a272:	c4 c1 7a 7f 32       	vmovdqu XMMWORD PTR [r10],xmm6
  40a277:	c4 81 7e 6f 3c 26    	vmovdqu ymm7,YMMWORD PTR [r14+r12*1]
  40a27d:	49 89 d4             	mov    r12,rdx
  40a280:	0f b6 d6             	movzx  edx,dh
  40a283:	49 c1 ec 18          	shr    r12,0x18
  40a287:	49 01 d2             	add    r10,rdx
  40a28a:	c4 c1 7e 7f 3e       	vmovdqu YMMWORD PTR [r14],ymm7
  40a28f:	4d 01 e1             	add    r9,r12
  40a292:	48 39 cf             	cmp    rdi,rcx
  40a295:	0f 87 de fd ff ff    	ja     40a079 <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0x39>
  40a29b:	e9 ef fd ff ff       	jmp    40a08f <void heavy_probe::groups<true>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long)+0x4f>

Disassembly of section __libc_freeres_fn:

Disassembly of section .fini:

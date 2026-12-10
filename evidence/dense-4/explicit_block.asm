
bench-explicit:     file format elf64-x86-64


Disassembly of section .init:

Disassembly of section .plt:

Disassembly of section .text:

000000000040bf60 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)>:
  40bf60:	f3 0f 1e fa          	endbr64
  40bf64:	55                   	push   rbp
  40bf65:	48 89 e5             	mov    rbp,rsp
  40bf68:	41 57                	push   r15
  40bf6a:	49 89 f7             	mov    r15,rsi
  40bf6d:	41 56                	push   r14
  40bf6f:	49 be ab aa aa aa aa 	movabs r14,0xaaaaaaaaaaaaaaab
  40bf76:	aa aa aa
  40bf79:	41 55                	push   r13
  40bf7b:	41 54                	push   r12
  40bf7d:	49 89 fc             	mov    r12,rdi
  40bf80:	53                   	push   rbx
  40bf81:	89 d3                	mov    ebx,edx
  40bf83:	48 83 e4 e0          	and    rsp,0xffffffffffffffe0
  40bf87:	48 8b 75 10          	mov    rsi,QWORD PTR [rbp+0x10]
  40bf8b:	49 39 f4             	cmp    r12,rsi
  40bf8e:	0f 86 ec 01 00 00    	jbe    40c180 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x220>
  40bf94:	48 8b 4d 28          	mov    rcx,QWORD PTR [rbp+0x28]
  40bf98:	48 8b 55 48          	mov    rdx,QWORD PTR [rbp+0x48]
  40bf9c:	48 8b 7d 20          	mov    rdi,QWORD PTR [rbp+0x20]
  40bfa0:	48 29 ca             	sub    rdx,rcx
  40bfa3:	49 89 c9             	mov    r9,rcx
  40bfa6:	48 89 d0             	mov    rax,rdx
  40bfa9:	49 f7 e6             	mul    r14
  40bfac:	48 8b 45 38          	mov    rax,QWORD PTR [rbp+0x38]
  40bfb0:	48 29 f8             	sub    rax,rdi
  40bfb3:	48 c1 e8 06          	shr    rax,0x6
  40bfb7:	48 c1 ea 07          	shr    rdx,0x7
  40bfbb:	48 39 c2             	cmp    rdx,rax
  40bfbe:	48 0f 47 d0          	cmova  rdx,rax
  40bfc2:	4c 89 e0             	mov    rax,r12
  40bfc5:	48 29 f0             	sub    rax,rsi
  40bfc8:	48 c1 e8 04          	shr    rax,0x4
  40bfcc:	48 39 c2             	cmp    rdx,rax
  40bfcf:	48 0f 47 d0          	cmova  rdx,rax
  40bfd3:	4c 2b 4d 40          	sub    r9,QWORD PTR [rbp+0x40]
  40bfd7:	48 c1 e2 04          	shl    rdx,0x4
  40bfdb:	48 01 f2             	add    rdx,rsi
  40bfde:	44 39 cb             	cmp    ebx,r9d
  40bfe1:	44 0f 46 cb          	cmovbe r9d,ebx
  40bfe5:	48 39 f2             	cmp    rdx,rsi
  40bfe8:	0f 86 05 02 00 00    	jbe    40c1f3 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x293>
  40bfee:	45 31 db             	xor    r11d,r11d
  40bff1:	44 8b 06             	mov    r8d,DWORD PTR [rsi]
  40bff4:	41 0f b6 c0          	movzx  eax,r8b
  40bff8:	41 c1 e8 08          	shr    r8d,0x8
  40bffc:	41 0f b7 04 47       	movzx  eax,WORD PTR [r15+rax*2]
  40c001:	41 83 c0 20          	add    r8d,0x20
  40c005:	41 89 c2             	mov    r10d,eax
  40c008:	45 39 c8             	cmp    r8d,r9d
  40c00b:	0f 87 4f 01 00 00    	ja     40c160 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x200>
  40c011:	66 85 c0             	test   ax,ax
  40c014:	0f 89 46 01 00 00    	jns    40c160 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x200>
  40c01a:	c5 fa 6f 0f          	vmovdqu xmm1,XMMWORD PTR [rdi]
  40c01e:	41 83 e2 0f          	and    r10d,0xf
  40c022:	c1 e8 04             	shr    eax,0x4
  40c025:	83 e0 7f             	and    eax,0x7f
  40c028:	c5 fa 7f 09          	vmovdqu XMMWORD PTR [rcx],xmm1
  40c02c:	4c 01 d1             	add    rcx,r10
  40c02f:	49 01 fa             	add    r10,rdi
  40c032:	48 89 cf             	mov    rdi,rcx
  40c035:	48 01 c8             	add    rax,rcx
  40c038:	4c 29 c7             	sub    rdi,r8
  40c03b:	c5 fe 6f 17          	vmovdqu ymm2,YMMWORD PTR [rdi]
  40c03f:	c5 fe 7f 11          	vmovdqu YMMWORD PTR [rcx],ymm2
  40c043:	44 8b 46 04          	mov    r8d,DWORD PTR [rsi+0x4]
  40c047:	41 0f b6 c8          	movzx  ecx,r8b
  40c04b:	41 c1 e8 08          	shr    r8d,0x8
  40c04f:	41 0f b7 0c 4f       	movzx  ecx,WORD PTR [r15+rcx*2]
  40c054:	41 83 c0 20          	add    r8d,0x20
  40c058:	89 cf                	mov    edi,ecx
  40c05a:	66 85 c9             	test   cx,cx
  40c05d:	0f 89 3d 01 00 00    	jns    40c1a0 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x240>
  40c063:	45 39 c8             	cmp    r8d,r9d
  40c066:	0f 87 34 01 00 00    	ja     40c1a0 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x240>
  40c06c:	c4 c1 7a 6f 1a       	vmovdqu xmm3,XMMWORD PTR [r10]
  40c071:	83 e7 0f             	and    edi,0xf
  40c074:	c1 e9 04             	shr    ecx,0x4
  40c077:	83 e1 7f             	and    ecx,0x7f
  40c07a:	c5 fa 7f 18          	vmovdqu XMMWORD PTR [rax],xmm3
  40c07e:	48 01 f8             	add    rax,rdi
  40c081:	4c 01 d7             	add    rdi,r10
  40c084:	49 89 c2             	mov    r10,rax
  40c087:	4d 29 c2             	sub    r10,r8
  40c08a:	c4 c1 7e 6f 22       	vmovdqu ymm4,YMMWORD PTR [r10]
  40c08f:	c5 fe 7f 20          	vmovdqu YMMWORD PTR [rax],ymm4
  40c093:	44 8b 56 08          	mov    r10d,DWORD PTR [rsi+0x8]
  40c097:	48 01 c8             	add    rax,rcx
  40c09a:	41 0f b6 ca          	movzx  ecx,r10b
  40c09e:	41 c1 ea 08          	shr    r10d,0x8
  40c0a2:	41 0f b7 0c 4f       	movzx  ecx,WORD PTR [r15+rcx*2]
  40c0a7:	41 83 c2 20          	add    r10d,0x20
  40c0ab:	41 89 c8             	mov    r8d,ecx
  40c0ae:	45 39 ca             	cmp    r10d,r9d
  40c0b1:	0f 87 09 01 00 00    	ja     40c1c0 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x260>
  40c0b7:	66 85 c9             	test   cx,cx
  40c0ba:	0f 89 00 01 00 00    	jns    40c1c0 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x260>
  40c0c0:	c5 fa 6f 2f          	vmovdqu xmm5,XMMWORD PTR [rdi]
  40c0c4:	41 83 e0 0f          	and    r8d,0xf
  40c0c8:	c1 e9 04             	shr    ecx,0x4
  40c0cb:	4c 01 c7             	add    rdi,r8
  40c0ce:	83 e1 7f             	and    ecx,0x7f
  40c0d1:	c5 fa 7f 28          	vmovdqu XMMWORD PTR [rax],xmm5
  40c0d5:	4c 01 c0             	add    rax,r8
  40c0d8:	49 89 c0             	mov    r8,rax
  40c0db:	48 01 c1             	add    rcx,rax
  40c0de:	4d 29 d0             	sub    r8,r10
  40c0e1:	c4 c1 7e 6f 30       	vmovdqu ymm6,YMMWORD PTR [r8]
  40c0e6:	c5 fe 7f 30          	vmovdqu YMMWORD PTR [rax],ymm6
  40c0ea:	8b 46 0c             	mov    eax,DWORD PTR [rsi+0xc]
  40c0ed:	44 0f b6 c0          	movzx  r8d,al
  40c0f1:	c1 e8 08             	shr    eax,0x8
  40c0f4:	47 0f b7 04 47       	movzx  r8d,WORD PTR [r15+r8*2]
  40c0f9:	83 c0 20             	add    eax,0x20
  40c0fc:	45 89 c2             	mov    r10d,r8d
  40c0ff:	41 39 c1             	cmp    r9d,eax
  40c102:	0f 82 d0 00 00 00    	jb     40c1d8 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x278>
  40c108:	66 45 85 c0          	test   r8w,r8w
  40c10c:	0f 89 c6 00 00 00    	jns    40c1d8 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x278>
  40c112:	c5 fa 6f 3f          	vmovdqu xmm7,XMMWORD PTR [rdi]
  40c116:	41 83 e2 0f          	and    r10d,0xf
  40c11a:	41 c1 e8 04          	shr    r8d,0x4
  40c11e:	48 83 c6 10          	add    rsi,0x10
  40c122:	4c 01 d7             	add    rdi,r10
  40c125:	41 83 e0 7f          	and    r8d,0x7f
  40c129:	41 bb 01 00 00 00    	mov    r11d,0x1
  40c12f:	c5 fa 7f 39          	vmovdqu XMMWORD PTR [rcx],xmm7
  40c133:	4c 01 d1             	add    rcx,r10
  40c136:	49 89 ca             	mov    r10,rcx
  40c139:	49 29 c2             	sub    r10,rax
  40c13c:	c4 c1 7e 6f 02       	vmovdqu ymm0,YMMWORD PTR [r10]
  40c141:	c5 fe 7f 01          	vmovdqu YMMWORD PTR [rcx],ymm0
  40c145:	4c 01 c1             	add    rcx,r8
  40c148:	48 39 f2             	cmp    rdx,rsi
  40c14b:	0f 86 e3 00 00 00    	jbe    40c234 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x2d4>
  40c151:	49 89 f5             	mov    r13,rsi
  40c154:	e9 98 fe ff ff       	jmp    40bff1 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x91>
  40c159:	0f 1f 80 00 00 00 00 	nop    DWORD PTR [rax+0x0]
  40c160:	45 84 db             	test   r11b,r11b
  40c163:	0f 84 87 00 00 00    	je     40c1f0 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x290>
  40c169:	4c 89 6d 10          	mov    QWORD PTR [rbp+0x10],r13
  40c16d:	4c 89 ee             	mov    rsi,r13
  40c170:	48 89 4d 28          	mov    QWORD PTR [rbp+0x28],rcx
  40c174:	48 89 7d 20          	mov    QWORD PTR [rbp+0x20],rdi
  40c178:	49 39 f4             	cmp    r12,rsi
  40c17b:	77 73                	ja     40c1f0 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x290>
  40c17d:	c5 f8 77             	vzeroupper
  40c180:	48 8b 45 30          	mov    rax,QWORD PTR [rbp+0x30]
  40c184:	48 39 45 18          	cmp    QWORD PTR [rbp+0x18],rax
  40c188:	0f 84 80 00 00 00    	je     40c20e <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x2ae>
  40c18e:	31 c0                	xor    eax,eax
  40c190:	48 8d 65 d8          	lea    rsp,[rbp-0x28]
  40c194:	5b                   	pop    rbx
  40c195:	41 5c                	pop    r12
  40c197:	41 5d                	pop    r13
  40c199:	41 5e                	pop    r14
  40c19b:	41 5f                	pop    r15
  40c19d:	5d                   	pop    rbp
  40c19e:	c3                   	ret
  40c19f:	90                   	nop
  40c1a0:	c4 c1 f9 6e fa       	vmovq  xmm7,r10
  40c1a5:	48 83 c6 04          	add    rsi,0x4
  40c1a9:	c4 e3 c1 22 c0 01    	vpinsrq xmm0,xmm7,rax,0x1
  40c1af:	48 89 75 10          	mov    QWORD PTR [rbp+0x10],rsi
  40c1b3:	c5 fa 7f 45 20       	vmovdqu XMMWORD PTR [rbp+0x20],xmm0
  40c1b8:	eb be                	jmp    40c178 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x218>
  40c1ba:	66 0f 1f 44 00 00    	nop    WORD PTR [rax+rax*1+0x0]
  40c1c0:	48 83 c6 08          	add    rsi,0x8
  40c1c4:	48 89 45 28          	mov    QWORD PTR [rbp+0x28],rax
  40c1c8:	48 89 75 10          	mov    QWORD PTR [rbp+0x10],rsi
  40c1cc:	48 89 7d 20          	mov    QWORD PTR [rbp+0x20],rdi
  40c1d0:	eb a6                	jmp    40c178 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x218>
  40c1d2:	66 0f 1f 44 00 00    	nop    WORD PTR [rax+rax*1+0x0]
  40c1d8:	48 83 c6 0c          	add    rsi,0xc
  40c1dc:	48 89 4d 28          	mov    QWORD PTR [rbp+0x28],rcx
  40c1e0:	48 89 75 10          	mov    QWORD PTR [rbp+0x10],rsi
  40c1e4:	48 89 7d 20          	mov    QWORD PTR [rbp+0x20],rdi
  40c1e8:	eb 8e                	jmp    40c178 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x218>
  40c1ea:	66 0f 1f 44 00 00    	nop    WORD PTR [rax+rax*1+0x0]
  40c1f0:	c5 f8 77             	vzeroupper
  40c1f3:	89 da                	mov    edx,ebx
  40c1f5:	4c 89 fe             	mov    rsi,r15
  40c1f8:	48 8d 7d 10          	lea    rdi,[rbp+0x10]
  40c1fc:	e8 8f fa ff ff       	call   40bc90 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)>
  40c201:	84 c0                	test   al,al
  40c203:	0f 85 7e fd ff ff    	jne    40bf87 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x27>
  40c209:	e9 80 ff ff ff       	jmp    40c18e <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x22e>
  40c20e:	48 8b 45 38          	mov    rax,QWORD PTR [rbp+0x38]
  40c212:	48 39 45 20          	cmp    QWORD PTR [rbp+0x20],rax
  40c216:	0f 85 72 ff ff ff    	jne    40c18e <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x22e>
  40c21c:	48 8b 5d 48          	mov    rbx,QWORD PTR [rbp+0x48]
  40c220:	b8 01 00 00 00       	mov    eax,0x1
  40c225:	48 39 5d 28          	cmp    QWORD PTR [rbp+0x28],rbx
  40c229:	0f 85 5f ff ff ff    	jne    40c18e <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x22e>
  40c22f:	e9 5c ff ff ff       	jmp    40c190 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x230>
  40c234:	48 89 75 10          	mov    QWORD PTR [rbp+0x10],rsi
  40c238:	48 89 4d 28          	mov    QWORD PTR [rbp+0x28],rcx
  40c23c:	48 89 7d 20          	mov    QWORD PTR [rbp+0x20],rdi
  40c240:	e9 33 ff ff ff       	jmp    40c178 <dense4::explicit_block(dense4::ExplicitBlock, unsigned char const*, unsigned short const*, unsigned int)+0x218>

Disassembly of section __libc_freeres_fn:

Disassembly of section .fini:
